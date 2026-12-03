# -*- coding: utf-8 -*-
"""SFF-8472 写码文件解析器。

支持三种布局(按文件大小自动识别):
  128 字节 → A0h 页低 128 字节 (Serial ID + 厂商区, 最常见写码文件)
  256 字节 → 完整 A0h 页 (字节 128-255 为保留区)
  512 字节 → A0h (256B) + A2h (256B) 诊断页

解析策略: 一律按规范解码; 对真实厂商文件中的不规范编码(疑似误填/双义字段/
保留位置位), 在 note 中给出备选解读, 绝不静默纠正。
"""

from __future__ import annotations

import hashlib
import struct
from pathlib import Path

from . import calib
from . import code_tables as ct
from .checksums import validate_a0, validate_a2
from .model import ChecksumResult, Field, ModuleSummary, ParseResult

# 报告分组标题
SEC_ID = "基础标识 (Base ID)"
SEC_COMPLIANCE = "收发合规码 (Compliance Codes)"
SEC_RATE = "编码与速率 (Encoding & Rate)"
SEC_LENGTH = "链路长度 (Link Length)"
SEC_VENDOR = "厂商信息 (Vendor Info)"
SEC_SPEC = "波长/线缆规格 (Wavelength / Cable Spec)"
SEC_CHECKSUM = "校验和 (Checksum)"
SEC_OPTIONS = "选项 (Options)"
SEC_DIAGTYPE = "诊断监控类型 (Diagnostic Type)"
SEC_VENDOR_AREA = "厂商自定义区 (Vendor Specific)"
SEC_RESERVED = "保留区 (Reserved)"

SEC_THRESH = "告警/警告门限 (Alarm & Warning Thresholds)"
SEC_CAL = "外部校准常数 (External Calibration)"
SEC_ENH = "增强特性 (Enhanced Features)"
SEC_DIAG = "实时诊断 (Real-time Diagnostics)"
SEC_STATUS = "状态与控制 (Status & Control)"
SEC_FLAGS = "告警/警告标志 (Alarm & Warning Flags)"
SEC_EQ = "均衡/加重控制 (EQ & Emphasis)"
SEC_PAGE = "页选择 (Page Select)"

# 字节 36 中属于线缆类的扩展合规码族 (SFF-8024 Table 4-4)
_CABLE_FAMILY_36 = {
    0x01, 0x08,           # 100G AOC / ACC (BER 5e-5)
    0x0B, 0x0C, 0x0D,     # 25GBASE-CR / CA-25G 族
    0x18, 0x19,           # 100G AOC / ACC (BER 1e-12)
    0x30, 0x31, 0x32, 0x33,  # 50GAUI/100GAUI-2/200GAUI-4 AOC/ACC
    0x3F, 0x40,           # 100GBASE-CR1/CR2/CR4, 50GBASE-CR 族
}

LAYOUT_A0_128 = "A0_LOWER_128"
LAYOUT_A0_256 = "A0_FULL_256"
LAYOUT_A0_A2 = "A0_PLUS_A2_512"


# =========================================================================
# 工具函数
# =========================================================================

def _f(page: str, addr: int, raw: bytes, name: str, value: str,
       section: str, kind: str = "code", note: str | None = None) -> Field:
    return Field(page=page, addr=addr, size=len(raw), raw=raw,
                 name=name, value=value, note=note, section=section, kind=kind)


def _ascii(raw: bytes) -> tuple[str, bool]:
    """解码规范 ASCII 字段(左对齐, 右侧空格补齐)。

    返回 (去尾部空格/零后的文本, 是否含非打印字节)。
    """
    bad = any(b != 0x20 and (b < 0x20 or b > 0x7E) for b in raw)
    text = raw.decode("ascii", "replace").rstrip(" \x00")
    return text, bad


def _ascii_value(raw: bytes) -> tuple[str, str | None]:
    """ASCII 字段 → (显示值, note)。全零→未指定。"""
    text, bad = _ascii(raw)
    if not text:
        return "未指定 (全 0/空白)", None
    note = "含非打印字符,已按 U+FFFD 替换显示" if bad else None
    return text, note


def _is_cable(a0: bytes) -> tuple[bool, str]:
    """判断线缆类模块: byte 8 bit3(有源)/bit2(无源), 或 byte 36 线缆族码。"""
    b8 = a0[8]
    if b8 & 0x08:
        return True, "有源线缆 (Active Cable)"
    if b8 & 0x04:
        return True, "无源线缆 (Passive Cable)"
    if a0[36] in _CABLE_FAMILY_36:
        return True, "线缆类 (由扩展合规码推断)"
    return False, ""


def _optical_conflict(a0: bytes) -> bool:
    """byte 8 线缆技术位已置位, 但 byte 3-7 又出现光合规码 → 编码歧义。"""
    if not (a0[8] & 0x0C):
        return False
    if (a0[3] & 0xF0) or a0[4] or a0[5] or a0[6]:
        return True
    return False


# =========================================================================
# 布局识别
# =========================================================================

def detect_layout(data: bytes) -> tuple[str, str, bytes | None, bytes | None, list[str]]:
    """按文件大小识别布局, 切出 A0h/A2h 页。

    返回 (布局代码, 布局描述, a0, a2, 注记列表)。
    """
    n = len(data)
    warns: list[str] = []

    if n < 128:
        raise ValueError(
            f"文件过小: {n} 字节。SFF-8472 写码文件至少应为 128 字节 (A0h 页低半页)。")

    if n == 128:
        return LAYOUT_A0_128, "A0h 页低 128 字节 (Serial ID + 厂商区)", data[:128], None, warns

    if 129 <= n <= 255:
        warns.append(f"文件大小 {n} 字节为非标准大小, 按前 128 字节 (A0h 低半页) 解析, "
                     f"其余 {n - 128} 字节被忽略。")
        return LAYOUT_A0_128, "A0h 页低 128 字节 (非标准文件大小)", data[:128], None, warns

    if n == 256:
        a0 = data[:256]
        desc = "完整 A0h 页 (字节 128-255 为保留区, 原 SFF-8079)"
        # 附加探测: 字节 128-255 也可能实际是 A2h 页低半页 (128+128 布局)
        tail = data[128:256]
        if any(tail) and tail[95] == (sum(tail[0:95]) & 0xFF):
            warns.append("字节 128-255 的 CC_DMI (偏移 95+128) 校验吻合且内容非零 — "
                         "该文件也可能是 A0h 低 128 字节 + A2h 低 128 字节的布局, "
                         "当前按完整 A0h 页解读, 其诊断内容请以 A2h 布局文件复核。")
        return LAYOUT_A0_256, desc, a0, None, warns

    if 257 <= n <= 511:
        warns.append(f"文件大小 {n} 字节为非标准大小, 按前 256 字节 (完整 A0h 页) 解析, "
                     f"其余 {n - 256} 字节被忽略。")
        return LAYOUT_A0_256, "完整 A0h 页 (非标准文件大小)", data[:256], None, warns

    # >= 512
    if n > 512:
        warns.append(f"文件大小 {n} 字节超出 A0h+A2h (512 字节) — "
                     f"仅分析前 512 字节, 其余 {n - 512} 字节(可能为厂商附加页)不在解析范围。")
    return (LAYOUT_A0_A2, "A0h 页 (256 字节) + A2h 诊断页 (256 字节)",
            data[:256], data[256:512], warns)


# =========================================================================
# A0h 页解码
# =========================================================================

def _decode_a0(a0: bytes) -> tuple[list[Field], ModuleSummary, list[str]]:
    fields: list[Field] = []
    warns: list[str] = []
    S = "A0h"
    is_cable, cable_type = _is_cable(a0)

    # ---- 基础标识 0-2 ----
    fields.append(_f(S, 0, a0[0:1], "标识符 (Identifier)",
                     ct.lookup(ct.IDENTIFIER, a0[0]), SEC_ID))
    fields.append(_f(S, 1, a0[1:2], "扩展标识符 (Ext. Identifier)",
                     ct.lookup(ct.EXT_IDENTIFIER, a0[1]), SEC_ID))
    conn = ct.lookup(ct.CONNECTOR, a0[2])
    conn_note = None
    if is_cable and a0[2] == 0x0B:
        conn_note = ("光尾纤通常不适用于线缆类模块 (此类产品物理连接器通常为 LC), "
                     "厂商疑似误填 — 按 SFF-8024 Table 4-3 如实解码")
    fields.append(_f(S, 2, a0[2:3], "连接器 (Connector)", conn, SEC_ID, note=conn_note))
    if conn_note:
        warns.append(f"字节 2 连接器码 0Bh (光尾纤) 与线缆类产品不符, 疑似厂商误填 (通常应为 07h LC)。")

    # ---- 合规码 3-10 ----
    comp_names = {
        3: "10G 以太网 / InfiniBand 合规码",
        4: "ESCON / SONET 合规码",
        5: "SONET 合规码 (续)",
        6: "以太网合规码 (Ethernet)",
        7: "FC 链路长度 (Link Length)",
        8: "FC 技术 / SFP+ 线缆技术",
        9: "FC 传输介质 (Transmission Media)",
        10: "FC 速度 (Speed)",
    }
    for off in range(3, 11):
        raw = a0[off:off + 1]
        bits, reserved = ct.decode_bits(a0[off], ct.BITS_COMPLIANCE[off])
        if bits:
            val = "; ".join(bits)
        else:
            val = "无置位 (0)"
        note = None
        if off == 4 and (a0[4] & 0x18):
            note = "SONET reach specifier 位已置位, 具体含义见 Table 5-4 (SR/IR/LR 变体)"
        if reserved:
            r = ", ".join(f"bit{b}" for b in reserved)
            note = (note + "; " if note else "") + f"保留位被置位: {r} (异常)"
        fields.append(_f(S, off, raw, comp_names[off], val, SEC_COMPLIANCE, kind="bits", note=note))

    # 编码与速率 11-13
    fields.append(_f(S, 11, a0[11:12], "编码 (Encoding)",
                     ct.lookup(ct.ENCODING, a0[11]), SEC_RATE))
    b12 = a0[12]
    rate_note = None
    if b12 == 0x00:
        rate_val = "00h = 未指定 (须由收发技术推断)"
    elif b12 == 0xFF:
        rate_val = "FFh = 速率 >25.4 GBd → 标称速率由字节 66 给出 (250 MBd 单位)"
        rate_note = "byte 12 = FFh: 高速率路径, 本字节的常规含义不适用"
    else:
        rate_val = f"{b12:02X}h = {b12} × 100 MBd = {b12 * 0.1:.1f} GBd"
    fields.append(_f(S, 12, a0[12:13], "标称速率 (Signaling Rate, Nominal)",
                     rate_val, SEC_RATE, note=rate_note))
    rate_id = ct.lookup(ct.RATE_IDENTIFIER, a0[13])
    rid_note = ct.RATE_ID_UNSPEC_NOTE if a0[13] in (0x03, 0x05, 0x07, 0x09, 0x0B, 0x0D, 0x0F, 0x11) else None
    fields.append(_f(S, 13, a0[13:14], "速率标识符 (Rate Identifier)",
                     rate_id, SEC_RATE, note=rid_note))

    # ---- 链路长度 14-19 ----
    def _len_u8(off: int, name: str, optical: str, cable: str) -> None:
        v = a0[off]
        val = cable if is_cable else optical
        fields.append(_f(S, off, a0[off:off + 1], name, val, SEC_LENGTH, kind="u8"))

    b14 = a0[14]
    if is_cable:
        v = "未知/未提供 (0 dB)" if b14 == 0 else f"{b14} dB"
    else:
        v = "不支持 SMF" if b14 == 0 else (">254 km" if b14 == 255 else f"{b14} km")
    fields.append(_f(S, 14, a0[14:15],
                     "SMF 长度 (km) / 铜缆衰减 @12.9 GHz", v, SEC_LENGTH))

    b15 = a0[15]
    if is_cable:
        v = "未知/未提供 (0 dB)" if b15 == 0 else f"{b15} dB"
    else:
        v = "不支持 SMF" if b15 == 0 else (">25.4 km" if b15 == 255 else f"{b15} × 100 m")
    fields.append(_f(S, 15, a0[15:16],
                     "SMF 长度 (100m) / 铜缆衰减 @25.78 GHz", v, SEC_LENGTH))

    for off, name, unit in ((16, "长度 (50µm OM2)", 10), (17, "长度 (62.5µm OM1)", 10)):
        v = a0[off]
        val = "不支持" if v == 0 else (f">2.54 km" if v == 255 else f"{v} × {unit} m")
        fields.append(_f(S, off, a0[off:off + 1], name, val, SEC_LENGTH))

    b18 = a0[18]
    b18_note = None
    if is_cable:
        v18 = ("不支持/未知 (0)" if b18 == 0 else
               (">254 m" if b18 == 255 else f"{b18} m"))
        val18 = f"线缆长度 = {v18}"
        if 0 < b18 < 255:
            b18_note = f"若按光模块解读, 此字节表示 OM4 长度 = {b18 * 10} m"
    else:
        v18 = "不支持" if b18 == 0 else (">2.54 km" if b18 == 255 else f"{b18} × 10 m")
        val18 = f"OM4 长度 = {v18}"
    fields.append(_f(S, 18, a0[18:19], "长度 (50µm OM4) / 线缆长度 (Active/Copper)",
                     val18, SEC_LENGTH, note=b18_note))

    b19 = a0[19]
    b19_note = None
    if is_cable:
        mult = ct.CABLE_LENGTH_MULTIPLIER[b19 >> 6]
        base = b19 & 0x3F
        addlen = base * mult
        total = (b18 if b18 < 255 else 0) + addlen
        val19 = (f"附加长度 = {base} × {mult:g} = {addlen:g} m; "
                 f"总长 = {b18} + {addlen:g} = {total:g} m")
        if base:
            b19_note = (f"按 Table 6-1 (bits7-6 乘数 {b19 >> 6:02b}b × {mult:g}, "
                        f"bits5-0 基准 {base} m); 若按光模块解读, 此字节表示 OM3 长度 = {b19 * 10} m")
        else:
            b19_note = "无附加长度; 若按光模块解读, 此字节表示 OM3 长度"
    else:
        val19 = ("不支持" if b19 == 0 else
                 (">2.54 km" if b19 == 255 else f"{b19} × 10 m"))
        val19 = f"OM3 长度 = {val19}"
    fields.append(_f(S, 19, a0[19:20], "长度 (50µm OM3) / 线缆附加长度 (Table 6-1)",
                     val19, SEC_LENGTH, note=b19_note))

    # ---- 厂商信息 20-59 / 68-91 ----
    name_val, name_note = _ascii_value(a0[20:36])
    fields.append(_f(S, 20, a0[20:36], "厂商名称 (Vendor Name)", name_val,
                     SEC_VENDOR, kind="ascii", note=name_note))

    # 字节 36 归合规码节
    fields.append(_f(S, 36, a0[36:37],
                     "扩展规范合规码 (Ext. Specification Compliance)",
                     ct.lookup(ct.EXT_SPEC_COMPLIANCE, a0[36]), SEC_COMPLIANCE))

    oui = a0[37:40]
    if any(oui):
        oui_val = ":".join(f"{b:02X}" for b in oui)
    else:
        oui_val = "00:00:00 = 未指定"
    fields.append(_f(S, 37, oui, "厂商 OUI (IEEE Company ID)", oui_val, SEC_VENDOR))

    pn_val, pn_note = _ascii_value(a0[40:56])
    fields.append(_f(S, 40, a0[40:56], "厂商料号 (Vendor PN)", pn_val,
                     SEC_VENDOR, kind="ascii", note=pn_note))
    rev_val, rev_note = _ascii_value(a0[56:60])
    fields.append(_f(S, 56, a0[56:60], "厂商版本 (Vendor Rev)", rev_val,
                     SEC_VENDOR, kind="ascii", note=rev_note))

    # ---- 波长/线缆规格 60-61 ----
    raw_wl = a0[60:62]
    wl_val = ""
    wl_note = None
    wl16 = struct.unpack_from(">H", raw_wl)[0]
    if a0[8] & 0x08 or a0[8] & 0x04:
        table = ct.BITS_CABLE_ACTIVE if a0[8] & 0x08 else ct.BITS_CABLE_PASSIVE
        kind_txt = "有源" if a0[8] & 0x08 else "无源"
        if not any(raw_wl):
            wl_val = "00h 00h = 未指定"
        else:
            hits: list[str] = []
            reserved_hits: list[str] = []
            for byte_off in (60, 61):
                for (bo, bit), desc in table.items():
                    if bo == byte_off and a0[byte_off] & (1 << bit):
                        if desc.startswith("保留"):
                            reserved_hits.append(f"字节{byte_off}.bit{bit}")
                        else:
                            hits.append(desc)
            wl_val = (f"{kind_txt}线缆规格位 (Table 8-{'2' if a0[8] & 0x08 else '1'}): "
                      + ("; ".join(hits) if hits else "无合规位置位"))
            if reserved_hits:
                wl_note = f"保留位被置位 (异常): {', '.join(reserved_hits)}"
            if wl16:
                alt = (f"该 16 位值若按波长解读为 {wl16} nm — "
                       "疑似厂商按波长填写 (AOC 常见做法)")
                wl_note = (wl_note + "; " + alt) if wl_note else alt
    else:
        if wl16 == 0:
            wl_val = "0000h = 波长未标明"
        else:
            wl_val = f"{wl16} nm"
    fields.append(_f(S, 60, raw_wl, "波长 (nm) / 线缆规格合规 (Table 8-1/8-2)",
                     wl_val, SEC_SPEC, note=wl_note))

    # 字节 62 归合规码节
    bits62, res62 = ct.decode_bits(a0[62], ct.BITS_FC_SPEED2)
    fields.append(_f(S, 62, a0[62:63], "FC 速度 2 (Fibre Channel Speed 2)",
                     "; ".join(bits62) if bits62 else "无置位 (0)", SEC_COMPLIANCE,
                     kind="bits",
                     note="保留位被置位 (异常)" if res62 else None))

    # 校验和字节 63 (占位, 结果在 checksums 列表)
    fields.append(_f(S, 63, a0[63:64], "CC_BASE (校验和)", "见「校验和验证」",
                     SEC_CHECKSUM, kind="checksum"))

    # ---- 选项 64-65 ----
    for off in (64, 65):
        bits, reserved = ct.decode_bits(a0[off], ct.BITS_OPTIONS[off])
        val = "; ".join(bits) if bits else "无置位 (0)"
        note = f"保留位被置位 (异常): {', '.join(f'bit{b}' for b in reserved)}" if reserved else None
        fields.append(_f(S, off, a0[off:off + 1], f"选项 (Options) 字节 {off}",
                         val, SEC_OPTIONS, kind="bits", note=note))

    # ---- 速率裕量 66-67 (依赖 byte 12) ----
    b66 = a0[66]
    b67 = a0[67]
    if b12 == 0xFF:
        if b66 == 0:
            v66 = "00h = 未用 (速率未给出)"
        else:
            v66 = f"{b66:02X}h = {b66} × 250 MBd = {b66 * 0.25:.2f} GBd (标称速率)"
        v67 = "00h = 未用" if b67 == 0 else f"±{b67}% (标称速率容差)"
    else:
        v66 = "00h = 未用" if b66 == 0 else f"{b66}% (高于标称的上限裕量)"
        v67 = "00h = 未用" if b67 == 0 else f"{b67}% (低于标称的下限裕量)"
    fields.append(_f(S, 66, a0[66:67],
                     "速率上限裕量 / 标称速率(byte12=FFh 时)", v66, SEC_RATE))
    fields.append(_f(S, 67, a0[67:68],
                     "速率下限裕量 / 容差(byte12=FFh 时)", v67, SEC_RATE))

    # ---- 厂商 SN / 日期码 68-91 ----
    sn_val, sn_note = _ascii_value(a0[68:84])
    fields.append(_f(S, 68, a0[68:84], "厂商序列号 (Vendor SN)", sn_val,
                     SEC_VENDOR, kind="ascii", note=sn_note))
    date_raw = a0[84:92]
    date_text, _ = _ascii(date_raw)
    digits = date_text[:6]
    lot = date_raw.decode("ascii", "replace")[6:8].rstrip(" \x00")
    if len(digits) == 6 and digits.isdigit() and 1 <= int(digits[2:4]) <= 12 \
            and 1 <= int(digits[4:6]) <= 31:
        date_val = (f"20{digits[0:2]}-{digits[2:4]}-{digits[4:6]}"
                    + (f" (批次: '{lot}')" if lot else " (批次: 空)"))
        date_note = None
    else:
        date_val = f"'{date_text}'"
        date_note = "日期码不符合 YYMMDD 格式 (Table 8-4), 原样显示"
    fields.append(_f(S, 84, date_raw, "日期码 (Date Code, YYMMDD+批次)", date_val,
                     SEC_VENDOR, kind="ascii", note=date_note))

    # ---- 诊断监控类型 92-94 ----
    b92 = a0[92]
    bits92, _ = ct.decode_bits(b92, ct.BITS_DIAG_TYPE)
    fields.append(_f(S, 92, a0[92:93], "诊断监控类型 (Diagnostic Monitoring Type)",
                     "; ".join(bits92) if bits92 else "无置位 (0 → 未实现 DDM)",
                     SEC_DIAGTYPE, kind="bits"))
    bits93, _ = ct.decode_bits(a0[93], ct.BITS_ENH_OPTIONS)
    fields.append(_f(S, 93, a0[93:94], "增强选项 (Enhanced Options)",
                     "; ".join(bits93) if bits93 else "无置位 (0)",
                     SEC_DIAGTYPE, kind="bits"))
    fields.append(_f(S, 94, a0[94:95], "SFF-8472 合规版本 (Compliance)",
                     ct.lookup(ct.SFF8472_REV, a0[94]), SEC_DIAGTYPE))

    fields.append(_f(S, 95, a0[95:96], "CC_EXT (校验和)", "见「校验和验证」",
                     SEC_CHECKSUM, kind="checksum"))

    # ---- 厂商自定义区 96-127 ----
    vs_raw = a0[96:128]
    vs_text, vs_bad = _ascii(vs_raw)
    if vs_text:
        vs_val = f"'{vs_text}'"
    else:
        vs_val = "空 (全 0/空白)"
    fields.append(_f(S, 96, vs_raw, "厂商自定义区 (Vendor Specific, 字节 96-127)",
                     vs_val, SEC_VENDOR_AREA, kind="vendor",
                     note="含非打印字符" if vs_bad else None))

    # ---- 保留区 128-255 (仅完整 A0h 文件) ----
    if len(a0) >= 256:
        res_raw = a0[128:256]
        res_val = "空 (全 0)" if not any(res_raw) else "非零内容 (原样保留)"
        fields.append(_f(S, 128, res_raw, "保留区 (原 SFF-8079, 字节 128-255)",
                         res_val, SEC_RESERVED, kind="reserved",
                         note=None if not any(res_raw) else "保留区含非零数据 (异常)"))

    # ---- 汇总 ----
    ddm = bool(b92 & 0x40)
    internal = bool(b92 & 0x20)
    external = bool(b92 & 0x10)
    if not ddm:
        calibration = "无 DDM"
    elif internal and external:
        calibration = "内部+外部校准位同时置位 (异常)"
        warns.append("字节 92 的内部校准 (bit5) 与外部校准 (bit4) 同时置位 — "
                     "按 SFF-8472 两者互斥, 按外部校准解读。")
    elif external:
        calibration = "外部校准"
    elif internal:
        calibration = "内部校准"
    else:
        calibration = "未声明 (bit5/4 均为 0)"
        warns.append("已实现 DDM 但校准类型位 (字节 92 bit5/bit4) 均为 0 — 按内部校准解读。")

    if is_cable and _optical_conflict(a0):
        warns.append("字节 8 线缆技术位与字节 3-7 的光/以太网合规码同时置位 — 编码存在歧义, "
                     "长度/波长字段按线缆解读。")

    summary = ModuleSummary(
        identifier=ct.lookup_plain(ct.IDENTIFIER, a0[0]),
        is_cable=is_cable,
        cable_type=cable_type,
        nominal_rate_gbd=(b66 * 0.25 if (b12 == 0xFF and b66) else
                          (b12 * 0.1 if b12 not in (0x00, 0xFF) else None)),
        vendor=_ascii(a0[20:36])[0],
        part_number=_ascii(a0[40:56])[0],
        serial=_ascii(a0[68:84])[0],
        date_code=date_val,
        wavelength_nm=None if (is_cable or wl16 == 0) else wl16,
        calibration=calibration,
        rev_compliance=ct.lookup_plain(ct.SFF8472_REV, a0[94]),
    )

    # 长度摘要
    if is_cable:
        mult = ct.CABLE_LENGTH_MULTIPLIER[b19 >> 6]
        total = (b18 if b18 < 255 else 0) + (b19 & 0x3F) * mult
        summary.length_desc = (f"线缆长度 {total:g} m"
                               if (b18 or b19) else "未标明")
    else:
        parts: list[str] = []
        if b14 and b14 < 255:
            parts.append(f"SMF {b14} km")
        elif b14 == 255:
            parts.append("SMF >254 km")
        if b15 and b15 < 255:
            parts.append(f"SMF {b15 * 100} m")
        for v, name in ((a0[16], "OM2"), (a0[17], "OM1"),
                        (a0[18], "OM4"), (a0[19], "OM3")):
            if 0 < v < 255:
                parts.append(f"{name} {v * 10} m")
            elif v == 255:
                parts.append(f"{name} >2.54 km")
        summary.length_desc = "; ".join(parts) if parts else "未标明"

    return fields, summary, warns


# =========================================================================
# A2h 页解码
# =========================================================================

def _decode_a2(a0: bytes, a2: bytes) -> tuple[list[Field], list[str]]:
    fields: list[Field] = []
    warns: list[str] = []
    S = "A2h"
    b92 = a0[92]
    ddm = bool(b92 & 0x40)
    external = bool(b92 & 0x10) and ddm
    cal = calib.parse_calibration(a2) if external else None
    no_ddm_note = None if ddm else "模块未实现 DDM (A0h 字节 92 bit6=0), 此值无效"

    # ---- 门限 0-55 ----
    for off, name, param in ct.THRESHOLDS:
        raw = a2[off:off + 2]
        if not any(raw):
            val = "未设置 (0000h)"
        else:
            main, alt = calib.convert(param, raw, cal)
            val = main + (f"  [{alt}]" if alt else "")
        fields.append(_f(S, off, raw, name, val, SEC_THRESH,
                         kind="u16", note=no_ddm_note))

    # ---- 56-94: 外部校准常数 或 增强特性区 ----
    if external:
        for off, name, fmt in ct.EXT_CAL_LAYOUT:
            raw = a2[off:off + 4] if fmt == "f32" else a2[off:off + 2]
            if fmt == "f32":
                v = calib.f32_be(raw)
                val = f"{v:g}"
            else:
                v = calib.slope_u8_8(raw) if fmt == "u8_8" else calib.offset_s16(raw)
                val = f"{v:g}"
            fields.append(_f(S, off, raw, name, val, SEC_CAL, kind=fmt))
        fields.append(_f(S, 92, a2[92:95], "保留 (字节 92-94)", "—",
                         SEC_CAL, kind="reserved"))
    else:
        for off, size, name in ct.ENHANCED_LAYOUT:
            raw = a2[off:off + size]
            if off == 66:
                val = f"{a2[66] * 0.1:.1f} W" if a2[66] else "未声明 (0)"
            elif off == 67:
                val = ct.lookup(ct.EXT_SPEC_COMPLIANCE, a2[67])
            else:
                val = "空 (全 0)" if not any(raw) else "非零 (原样保留)"
            fields.append(_f(S, off, raw, name, val, SEC_ENH,
                             kind="u8" if size == 1 else "raw"))

    # CC_DMI 占位
    fields.append(_f(S, 95, a2[95:96], "CC_DMI (校验和)", "见「校验和验证」",
                     SEC_CHECKSUM, kind="checksum"))

    # ---- 实时诊断 96-109 ----
    dnd = bool(a2[110] & 0x01)
    for off, name, param in ct.DIAG_FIELDS:
        raw = a2[off:off + 2]
        if not any(raw):
            val = "0 (未上报)"
            note = no_ddm_note
        else:
            main, alt = calib.convert(param, raw, cal)
            val = main + (f"  [{alt}]" if alt else "")
            note = no_ddm_note
        if dnd and any(raw):
            note = ((note + "; ") if note else "") + "Data_Not_Ready=1, 诊断数据未就绪"
        fields.append(_f(S, off, raw, name, val, SEC_DIAG, kind="u16", note=note))

    # ---- 状态与控制 110-111 ----
    bits110, _ = ct.decode_bits(a2[110], ct.BITS_STATUS_110)
    fields.append(_f(S, 110, a2[110:111], "状态/控制 (Status/Control)",
                     "; ".join(bits110) if bits110 else "无置位 (0)",
                     SEC_STATUS, kind="bits"))
    fields.append(_f(S, 111, a2[111:112], "保留 (原 SFF-8079)", "—",
                     SEC_STATUS, kind="reserved"))

    # ---- 告警标志 112-113 ----
    for off, table in ((112, ct.BITS_ALARM_112), (113, ct.BITS_ALARM_113)):
        bits, res = ct.decode_bits(a2[off], table)
        val = "; ".join(bits) if bits else "无标志置位"
        note = "保留位被置位 (异常)" if res else None
        fields.append(_f(S, off, a2[off:off + 1],
                         "告警标志 (Alarm Flags)", val, SEC_FLAGS,
                         kind="bits", note=note))

    # ---- 均衡/加重 114-115 ----
    b114 = a2[114]
    fields.append(_f(S, 114, a2[114:115], "TX 输入均衡控制 (Tx Input EQ)",
                     f"RATE=HIGH: {ct.EQ_NIBBLE_DESC[b114 >> 4]}; "
                     f"RATE=LOW: {ct.EQ_NIBBLE_DESC[b114 & 0xF]}",
                     SEC_EQ, kind="bits"))
    b115 = a2[115]
    fields.append(_f(S, 115, a2[115:116], "RX 输出加重控制 (Rx Output Emphasis)",
                     f"RATE=HIGH: {ct.EMPH_NIBBLE_DESC[b115 >> 4]}; "
                     f"RATE=LOW: {ct.EMPH_NIBBLE_DESC[b115 & 0xF]}",
                     SEC_EQ, kind="bits"))

    # ---- 警告标志 116-117 ----
    for off, table in ((116, ct.BITS_WARNING_116), (117, ct.BITS_WARNING_117)):
        bits, res = ct.decode_bits(a2[off], table)
        val = "; ".join(bits) if bits else "无标志置位"
        note = "保留位被置位 (异常)" if res else None
        fields.append(_f(S, off, a2[off:off + 1],
                         "警告标志 (Warning Flags)", val, SEC_FLAGS,
                         kind="bits", note=note))

    # ---- 扩展状态 118-119 ----
    for off, table in ((118, ct.BITS_EXT_STATUS_118), (119, ct.BITS_EXT_STATUS_119)):
        bits, res = ct.decode_bits(a2[off], table)
        val = "; ".join(bits) if bits else "无置位 (0)"
        note = "保留位被置位 (异常)" if res else None
        fields.append(_f(S, off, a2[off:off + 1],
                         "扩展模块控制/状态 (Extended Ctrl/Status)", val,
                         SEC_STATUS, kind="bits", note=note))

    # ---- 厂商自定义与页选择 120-127 ----
    vs_raw = a2[120:127]
    vs_text, _ = _ascii(vs_raw)
    fields.append(_f(S, 120, vs_raw, "厂商自定义区 (字节 120-126)",
                     f"'{vs_text}'" if vs_text else "空 (全 0/空白)",
                     SEC_VENDOR_AREA, kind="vendor"))
    b127 = a2[127]
    ps_val = ("00h = 页 00h/01h (默认)" if b127 == 0
              else f"{b127:02X}h (非默认页)")
    fields.append(_f(S, 127, a2[127:128], "页选择 (Page Select)", ps_val,
                     SEC_PAGE,
                     note=None if b127 == 0 else
                     "页选择值非 0 — 本文件未含对应页上半区数据, 无法核对"))

    if not ddm:
        warns.append("A2h 字节 92 bit6=0: 模块未实现数字诊断监控 (DDM), "
                     "A2h 页内容为无效/占位数据。")
    return fields, warns


# =========================================================================
# 顶层入口
# =========================================================================

def parse_bytes(data: bytes, source: str = "<memory>", path: str = "") -> ParseResult:
    """解析一段写码文件字节。"""
    layout_code, layout_desc, a0, a2, layout_warns = detect_layout(data)

    result = ParseResult(
        source=source,
        path=path,
        size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        layout_code=layout_code,
        layout_desc=layout_desc,
        a0=a0,
        a2=a2,
        warnings=list(layout_warns),
    )

    a0_fields, summary, warns = _decode_a0(a0)
    result.fields.extend(a0_fields)
    result.warnings.extend(warns)

    if a2 is not None:
        a2_fields, a2_warns = _decode_a2(a0, a2)
        result.fields.extend(a2_fields)
        result.warnings.extend(a2_warns)
        # 校准状态回填到 summary
        result.summary = summary
    else:
        result.summary = summary

    # 校验和
    result.checksums.extend(validate_a0(a0))
    if a2 is not None:
        result.checksums.append(validate_a2(a2))

    for c in result.checksums:
        if not c.valid:
            if c.name == "CC_DMI":
                result.warnings.append(
                    f"CC_DMI 校验失败 (存储 {c.stored:02X}h ≠ 计算 {c.computed:02X}h)。"
                    "注: 该值规范定义为模块启动时快照, 写码文件可能合法失配, 请结合使用场景判断。")
            else:
                result.warnings.append(
                    f"{c.name} 校验失败: 存储 {c.stored:02X}h ≠ 计算 {c.computed:02X}h "
                    f"(覆盖 {c.covers})。")

    return result


def parse_file(path: str | Path) -> ParseResult:
    """解析一个写码文件。"""
    p = Path(path)
    data = p.read_bytes()
    return parse_bytes(data, source=p.name, path=str(p))
