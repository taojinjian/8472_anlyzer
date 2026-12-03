# -*- coding: utf-8 -*-
"""A2h 诊断数据换算。

内部校准 (SFF-8472 §9.2, Rev 12.5a p36):
  温度     s16 × 1/256 °C
  电压     u16 × 100 µV      → V
  偏置     u16 × 2 µA        → mA
  光功率   u16 × 0.1 µW      → mW (同时给 dBm)
  激光温度 s16 × 1/256 °C
  TEC 电流 s16 × 0.1 mA

外部校准 (SFF-8472 §9.3, Rev 12.5a p38-39):
  T      = T_slope × AD + T_off          (结果单位 1/256 °C)
  V      = V_slope × AD + V_off          (结果单位 100 µV)
  I      = I_slope × AD + I_off          (结果单位 2 µA)
  TX_PWR = TXP_slope × AD + TXP_off      (结果单位 0.1 µW)
  RX_PWR = Rx_PWR(4)·AD⁴ + Rx_PWR(3)·AD³ + Rx_PWR(2)·AD²
           + Rx_PWR(1)·AD + Rx_PWR(0)   (结果单位 0.1 µW)
  slope 为无符号 8.8 定点 (MSB + LSB/256), offset 为 16 位有符号大端,
  Rx_PWR(n) 为 IEEE-754 单精度大端浮点。
"""

from __future__ import annotations

import math
import struct

# 参数键 → (内部量纲换算函数名, 单位文本)
_PARAMS = {
    "temp":       ("temp",     "°C"),
    "voltage":    ("voltage",  "V"),
    "bias":       ("current",  "mA"),
    "tx_power":   ("power",    "mW"),
    "rx_power":   ("power",    "mW"),
    "laser_temp": ("temp",     "°C"),
    "tec":        ("tec",      "mA"),
}


def slope_u8_8(raw2: bytes) -> float:
    """无符号 8.8 定点: MSB + LSB/256 (SFF-8472 Table 9-7)。"""
    return raw2[0] + raw2[1] / 256.0


def offset_s16(raw2: bytes) -> float:
    """16 位有符号大端偏移 (SFF-8472 Table 9-8)。"""
    return float(struct.unpack_from(">h", raw2)[0])


def f32_be(raw4: bytes) -> float:
    """IEEE-754 单精度大端浮点 (SFF-8472 Table 9-9/9-10)。"""
    return float(struct.unpack_from(">f", raw4)[0])


def _fmt(value: float, digits: int) -> str:
    return f"{value:.{digits}f}".rstrip("0").rstrip(".") or "0"


def _dbm(mw: float) -> str | None:
    if mw > 0:
        return f"{10 * math.log10(mw):.2f} dBm"
    return None


def parse_calibration(a2: bytes) -> dict | None:
    """从 A2h 字节 56-91 读取外部校准常数 (Table 9-6 布局)。

    返回 dict; 若区域全零返回 None (表示恒等/未提供)。
    """
    raw = a2[56:92]
    if not any(raw):
        return None
    cal = {
        "rx4": f32_be(a2[56:60]),
        "rx3": f32_be(a2[60:64]),
        "rx2": f32_be(a2[64:68]),
        "rx1": f32_be(a2[68:72]),
        "rx0": f32_be(a2[72:76]),
        "i_slope": slope_u8_8(a2[76:78]), "i_off": offset_s16(a2[78:80]),
        "txp_slope": slope_u8_8(a2[80:82]), "txp_off": offset_s16(a2[82:84]),
        "t_slope": slope_u8_8(a2[84:86]), "t_off": offset_s16(a2[86:88]),
        "v_slope": slope_u8_8(a2[88:90]), "v_off": offset_s16(a2[90:92]),
    }
    return cal


def _convert_internal(param: str, raw16: bytes) -> tuple[str, str]:
    """内部校准: 原始 16 位大端 → (主值文本, 备选值文本)。"""
    kind = _PARAMS[param][0]
    if kind == "temp":
        ad = struct.unpack_from(">h", raw16)[0]
        return f"{ad / 256:.3f} °C", ""
    if kind == "voltage":
        ad = struct.unpack_from(">H", raw16)[0]
        return f"{ad * 1e-4:.4f} V", f"原始值 {ad} × 100 µV"
    if kind == "current":
        ad = struct.unpack_from(">H", raw16)[0]
        return f"{ad * 2 / 1000:.3f} mA", f"原始值 {ad} × 2 µA"
    if kind == "power":
        ad = struct.unpack_from(">H", raw16)[0]
        mw = ad * 1e-4
        main = f"{mw:.4f} mW"
        dbm = _dbm(mw)
        alt = f"原始值 {ad} × 0.1 µW" + (f"; {dbm}" if dbm else "")
        return main, alt
    if kind == "tec":
        ad = struct.unpack_from(">h", raw16)[0]
        return f"{ad / 10:.1f} mA", f"原始值 {ad} × 0.1 mA (正=制冷, 负=制热)"
    raise ValueError(f"未知参数: {param}")


def _convert_external(param: str, raw16: bytes, cal: dict) -> tuple[str, str]:
    """外部校准: 原始 A/D 值 → 物理量 (§9.3 公式, 结果量纲与内部校准一致)。"""
    kind = _PARAMS[param][0]
    ad_u = struct.unpack_from(">H", raw16)[0]
    ad_s = struct.unpack_from(">h", raw16)[0]

    if kind == "temp":
        # 结果单位 1/256 °C
        t_256 = cal["t_slope"] * ad_s + cal["t_off"]
        return f"{t_256 / 256:.3f} °C", f"{cal['t_slope']}×({ad_s})+{cal['t_off']}"
    if kind == "voltage":
        # 结果单位 100 µV
        v_100uv = cal["v_slope"] * ad_u + cal["v_off"]
        return f"{v_100uv * 1e-4:.4f} V", f"{cal['v_slope']}×({ad_u})+{cal['v_off']}"
    if kind == "current":
        # 结果单位 2 µA
        i_2ua = cal["i_slope"] * ad_u + cal["i_off"]
        return f"{i_2ua * 2 / 1000:.3f} mA", f"{cal['i_slope']}×({ad_u})+{cal['i_off']}"
    if kind == "power" and param == "tx_power":
        # 结果单位 0.1 µW
        txp_01uw = cal["txp_slope"] * ad_u + cal["txp_off"]
        mw = txp_01uw * 1e-4
        main = f"{mw:.4f} mW"
        dbm = _dbm(mw)
        alt = f"{cal['txp_slope']}×({ad_u})+{cal['txp_off']}"
        if dbm:
            alt += f"; {dbm}"
        return main, alt
    if kind == "power" and param == "rx_power":
        # 四阶多项式, 结果单位 0.1 µW
        poly = (cal["rx4"] * ad_u ** 4 + cal["rx3"] * ad_u ** 3
                + cal["rx2"] * ad_u ** 2 + cal["rx1"] * ad_u + cal["rx0"])
        mw = poly * 1e-4
        main = f"{mw:.4f} mW"
        dbm = _dbm(mw)
        alt = (f"{_fmt(cal['rx4'], 6)}·AD⁴+{_fmt(cal['rx3'], 6)}·AD³"
               f"+{_fmt(cal['rx2'], 6)}·AD²+{_fmt(cal['rx1'], 6)}·AD"
               f"+{_fmt(cal['rx0'], 6)}")
        if dbm:
            alt += f"; {dbm}"
        return main, alt
    if kind == "tec":
        # TEC 电流仅为内部校准定义 (§9.1); 外部校准模块按内部量纲显示
        return _convert_internal("tec", raw16)
    raise ValueError(f"未知参数: {param}")


def convert(param: str, raw16: bytes, cal: dict | None) -> tuple[str, str]:
    """把一个 16 位诊断/门限原始值换算为可读文本。

    param : temp / voltage / bias / tx_power / rx_power / laser_temp / tec
    cal   : 外部校准常数 dict (parse_calibration 的结果);
            None 表示内部校准(直接按量纲换算)。
    返回 (主值文本, 备选说明文本)。
    """
    if cal is None:
        return _convert_internal(param, raw16)
    return _convert_external(param, raw16, cal)
