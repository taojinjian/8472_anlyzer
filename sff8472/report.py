# -*- coding: utf-8 -*-
"""生成中文可读文本报告。

表格使用 unicodedata.east_asian_width 做 CJK 双宽对齐;
note 行以 "!" 前缀缩进显示在字段下方。
"""

from __future__ import annotations

import unicodedata
from datetime import datetime

from .hexdump import hexdump
from .model import ParseResult

TOOL_NAME = "SFF-8472 写码文件分析器"
TOOL_VERSION = "1.0.0"
SPECS = "SFF-8472 Rev 12.5a · SFF-8024 Rev 4.13"

LINE = "=" * 78
THIN = "-" * 78


def _width(s: str) -> int:
    """按显示宽度计算字符串宽度 (CJK 算 2 列)。"""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def _pad(s: str, width: int) -> str:
    """右侧补空格到指定显示宽度。"""
    gap = width - _width(s)
    return s + " " * (gap if gap > 0 else 0)


def _truncate_hex(field_hex: str, max_bytes: int = 8) -> str:
    parts = field_hex.split(" ")
    if len(parts) <= max_bytes:
        return field_hex
    return " ".join(parts[:max_bytes]) + " …"


def _addr_desc(addr: int, size: int) -> str:
    if size == 1:
        return f"0x{addr:02X}"
    return f"0x{addr:02X}-{addr + size - 1:02X}"


def build_report(result: ParseResult) -> str:
    """生成完整文本报告。"""
    out: list[str] = []
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    out.append(LINE)
    out.append(f"{TOOL_NAME} v{TOOL_VERSION}")
    out.append(f"依据规范: {SPECS}")
    out.append(LINE)
    out.append(_pad("文件", 10) + f": {result.source}")
    if result.path:
        out.append(_pad("路径", 10) + f": {result.path}")
    out.append(_pad("大小", 10) + f": {result.size} 字节 (0x{result.size:X})")
    out.append(_pad("布局", 10) + f": {result.layout_desc}")
    out.append(_pad("SHA-256", 10) + f": {result.sha256}")
    out.append(_pad("分析时间", 10) + f": {now}")

    # ---- 摘要 ----
    s = result.summary
    out.append(THIN)
    out.append("模块摘要")
    out.append(THIN)
    rows = [
        ("类型", f"{s.identifier}" + (f" · {s.cable_type}" if s.cable_type else "")),
        ("厂商/料号", f"{s.vendor or '—'} / {s.part_number or '—'}"),
        ("序列号", s.serial or "—"),
        ("日期码", s.date_code or "—"),
        ("标称速率", f"{s.nominal_rate_gbd:g} GBd" if s.nominal_rate_gbd is not None else "未指定"),
        ("长度", s.length_desc or "未标明"),
        ("波长", f"{s.wavelength_nm} nm" if s.wavelength_nm else "—"),
        ("校准方式", s.calibration or "—"),
        ("SFF-8472 版本", s.rev_compliance),
    ]
    for k, v in rows:
        out.append(f"  {_pad(k, 12)}: {v}")

    # ---- 校验和 ----
    out.append(THIN)
    out.append("校验和验证")
    out.append(THIN)
    for c in result.checksums:
        status = "通过" if c.valid else "失败 ✗"
        out.append(f"  {_pad(c.name, 8)} {_pad(c.page + ' 字节 ' + str(c.addr), 14)} "
                   f"覆盖 {_pad(c.covers, 24)} "
                   f"存储 {c.stored:02X}h | 计算 {c.computed:02X}h | {status}")
        if c.note:
            out.append(f"      注: {c.note}")

    # ---- 字段表 (按连续同节分组) ----
    for page in ([p for p in ("A0h", "A2h") if result.fields_of_page(p)]):
        out.append(THIN)
        out.append(f"字段解码 — {page}")
        out.append(THIN)
        out.append(f"  {_pad('地址', 11)} {_pad('长', 3)} {_pad('原始值', 26)} "
                   f"{_pad('字段', 34)} 解码值")
        current_section = None
        for f in result.fields_of_page(page):
            if f.section != current_section:
                current_section = f.section
                out.append(f"  ── {f.section} " + "─" * max(1, 60 - _width(f.section) - 4))
            out.append(f"  {_pad(_addr_desc(f.addr, f.size), 11)} {_pad(str(f.size), 3)} "
                       f"{_pad(_truncate_hex(f.hex), 26)} {_pad(f.name, 34)} {f.value}")
            if f.note:
                out.append(f"  {_pad('', 11)} {_pad('', 3)} {_pad('', 26)} "
                           f"{'':34} ! {f.note}")

    # ---- 警告 ----
    if result.warnings:
        out.append(THIN)
        out.append(f"警告与提示 ({len(result.warnings)} 条)")
        out.append(THIN)
        for i, w in enumerate(result.warnings, 1):
            out.append(f"  {i}. {w}")

    # ---- HEX DUMP ----
    out.append(THIN)
    out.append("原始数据 HEX DUMP")
    out.append(THIN)
    if result.a0 is not None:
        out.append(f"── A0h 页 ──")
        out.append(hexdump(result.a0[:128], base=0))
        if len(result.a0) > 128:
            out.append(f"── A0h 字节 128-255 (保留区) ──")
            out.append(hexdump(result.a0[128:], base=128))
    if result.a2 is not None:
        out.append("── A2h 诊断页 ──")
        out.append(hexdump(result.a2, base=0))

    out.append(LINE)
    out.append("报告结束。字段解码依据 SFF-8472 Rev 12.5a 与 SFF-8024 Rev 4.13;")
    out.append("对不规范编码按规范如实解读并在提示中给出备选说明, 未做任何自动纠正。")
    out.append(LINE)
    return "\n".join(out)


def write_text(result: ParseResult, path: str) -> None:
    """把报告写入 UTF-8 文本文件 (CRLF, Windows 记事本友好)。"""
    text = build_report(result)
    with open(path, "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(text)
