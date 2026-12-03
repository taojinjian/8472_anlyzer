# -*- coding: utf-8 -*-
"""测试数据构造器: 真实样例 + 合成 256B/512B 写码文件 (内存构造, 不落盘)。

CC_DMI 等校验和在测试内联计算, 不调用被测库函数, 避免自我循环验证。
"""

from __future__ import annotations

import struct
from pathlib import Path

SAMPLE_PATH = Path(__file__).resolve().parent.parent / "bin" / "25G-AOC-5-Juniper.bin"


def load_sample() -> bytes:
    """读取真实样例 25G-AOC-5-Juniper.bin (128 字节)。"""
    return SAMPLE_PATH.read_bytes()


def make_256b() -> bytes:
    """256B: 样例 + 128 零字节 (完整 A0h 页, 保留区全零)。"""
    return load_sample() + b"\x00" * 128


def make_256b_ambiguous() -> bytes:
    """256B: 样例 + A2h 低半页 (触发 "也可能是 A0h+A2h 低半页布局" 警告)。"""
    return load_sample() + make_a2_page()[:128]


def make_a2_page(rx1: float = 1.0) -> bytes:
    """构造一个内部校准的 A2h 页 (256 字节)。

    门限与诊断值取可识别的整数, 便于断言:
      温度高告警 40.00°C / 电压高告警 3.63 V / 偏置高告警 90 mA / TX 功率高告警 2 mW
      实时: 温度 25.00°C / Vcc 3.30 V / 偏置 40 mA / TX 0.80 mW / RX 0.30 mW
    rx1: Rx_PWR(1) 多项式系数 (仅外部校准文件使用; 内部校准文件此区域被
         增强特性区占用, 该参数被忽略)。
    """
    page = bytearray(256)

    def put16(off: int, value: int) -> None:
        page[off:off + 2] = struct.pack(">H", value & 0xFFFF)

    # —— 告警/警告门限 (Table 9-5) ——
    put16(0, 40 * 256)          # 温度高告警 40.00 °C
    put16(2, -10 * 256)         # 温度低告警 -10.00 °C
    put16(4, 35 * 256)          # 温度高警告 35.00 °C
    put16(6, 5 * 256)           # 温度低警告 5.00 °C
    put16(8, 36300)             # 电压高告警 3.63 V
    put16(10, 29700)            # 电压低告警 2.97 V
    put16(12, 35200)            # 电压高警告 3.52 V
    put16(14, 30800)            # 电压低警告 3.08 V
    put16(16, 45000)            # 偏置高告警 90 mA
    put16(18, 10000)            # 偏置低告警 20 mA
    put16(20, 40000)            # 偏置高警告 80 mA
    put16(22, 15000)            # 偏置低警告 30 mA
    put16(24, 20000)            # TX 功率高告警 2.0000 mW
    put16(26, 5000)             # TX 功率低告警 0.5000 mW
    put16(28, 18000)            # TX 功率高警告 1.8000 mW
    put16(30, 7000)             # TX 功率低警告 0.7000 mW
    put16(32, 10000)            # RX 功率高告警 1.0000 mW
    put16(34, 1000)             # RX 功率低告警 0.1000 mW
    put16(36, 8000)             # RX 功率高警告 0.8000 mW
    put16(38, 3000)             # RX 功率低警告 0.3000 mW
    # 40-55: 可选激光温度/TEC 门限留零 (未实现)

    # —— 实时诊断 (Table 9-16) ——
    put16(96, 25 * 256)         # 温度 25.00 °C
    put16(98, 33000)            # Vcc 3.30 V
    put16(100, 20000)           # TX 偏置 40 mA
    put16(102, 8000)            # TX 功率 0.80 mW (= -0.97 dBm)
    put16(104, 3000)            # RX 功率 0.30 mW (= -5.23 dBm)
    # 106-109: 可选激光温度/TEC 留零
    page[110] = 0x00            # Data_Not_Ready = 0 (数据就绪)
    page[127] = 0x00            # 页选择 = 00h

    # CC_DMI: 内联计算 (不调用被测库)
    page[95] = sum(page[0:95]) & 0xFF
    return bytes(page)


def make_512b_internal() -> bytes:
    """512B: 样例 A0h 低半页 + 128 零 + 内部校准 A2h 页。"""
    return load_sample() + b"\x00" * 128 + make_a2_page()


def make_512b_external(rx1: float = 1.0) -> bytes:
    """512B: 外部校准版 — A0h byte92 改 0x50, A2h 56-91 填恒等校准常数。

    byte 92: 0x68 → 0x50 (DDM bit6 + 外部校准 bit4); CC_EXT 内联重算回写。
    恒等校准 (slope=1.0, offset=0, Rx_PWR(1)=rx1 其余系数 0) 使外部换算
    结果与内部量纲一致, 便于复用内部校准的期望值断言。
    """
    a0 = bytearray(load_sample() + b"\x00" * 128)
    a0[92] = 0x50
    a0[95] = sum(a0[64:95]) & 0xFF          # 内联重算 CC_EXT

    a2 = bytearray(make_a2_page())
    # Rx_PWR 多项式: (1)=rx1, 其余 0
    a2[56:76] = b"\x00" * 20                # Rx_PWR(4..2), Rx_PWR(0) = 0
    a2[68:72] = struct.pack(">f", rx1)      # Rx_PWR(1)
    # 斜率 1.0 (u8.8 = 0x0100), 偏移 0 (s16)
    for off in (76, 80, 84, 88):
        a2[off:off + 2] = b"\x01\x00"
    for off in (78, 82, 86, 90):
        a2[off:off + 2] = b"\x00\x00"
    a2[95] = sum(a2[0:95]) & 0xFF           # 内联重算 CC_DMI
    return bytes(a0) + bytes(a2)
