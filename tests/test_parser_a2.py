# -*- coding: utf-8 -*-
"""A2h 解码测试: 合成 512B 内部/外部校准文件、边界与布局探测。"""

from __future__ import annotations

import unittest

from sff8472 import LAYOUT_A0_A2, parse_bytes
from tests.fixtures import (
    load_sample, make_256b, make_256b_ambiguous,
    make_512b_external, make_512b_internal,
)


def _field(result, addr: int):
    hits = [f for f in result.fields if f.addr == addr and f.page == "A2h"]
    assert hits, f"未找到 A2h 字节 {addr}"
    return hits[0]


def _a0_field(result, addr: int):
    hits = [f for f in result.fields if f.addr == addr and f.page == "A0h"]
    assert hits, f"未找到 A0h 字节 {addr}"
    return hits[0]


class Test512Internal(unittest.TestCase):
    """内部校准 512B 合成文件。"""

    @classmethod
    def setUpClass(cls):
        cls.r = parse_bytes(make_512b_internal(), source="512-internal")

    def test_layout(self):
        self.assertEqual(self.r.layout_code, LAYOUT_A0_A2)
        self.assertIsNotNone(self.r.a2)
        self.assertEqual(self.r.summary.calibration, "内部校准")

    def test_cc_dmi_valid(self):
        by_name = {c.name: c for c in self.r.checksums}
        self.assertIn("CC_DMI", by_name)
        self.assertTrue(by_name["CC_DMI"].valid)
        # A0h 校验和不受追加 A2h 页影响
        self.assertTrue(by_name["CC_BASE"].valid)
        self.assertTrue(by_name["CC_EXT"].valid)

    def test_thresholds(self):
        cases = [
            (0, "40.000 °C"),
            (2, "-10.000 °C"),
            (8, "3.6300 V"),
            (10, "2.9700 V"),
            (16, "90.000 mA"),
            (24, "2.0000 mW"),
            (32, "1.0000 mW"),
        ]
        for addr, expect in cases:
            self.assertIn(expect, _field(self.r, addr).value,
                          f"A2h 字节 {addr} 门限错误")
        # 可选激光温度门限未设置
        self.assertIn("未设置", _field(self.r, 40).value)

    def test_realtime_diagnostics(self):
        cases = [
            (96, "25.000 °C"),
            (98, "3.3000 V"),
            (100, "40.000 mA"),
            (102, "0.8000 mW"),
            (104, "0.3000 mW"),
        ]
        for addr, expect in cases:
            self.assertIn(expect, _field(self.r, addr).value,
                          f"A2h 字节 {addr} 诊断错误")
        # dBm 换算
        self.assertIn("-0.97 dBm", _field(self.r, 102).value)
        self.assertIn("-5.23 dBm", _field(self.r, 104).value)

    def test_enhanced_area_present(self):
        """内部校准 → A2h 56-94 按增强特性区 (Table 9-11) 解读。"""
        sections = {f.addr: f.section for f in self.r.fields if f.page == "A2h"}
        self.assertIn("增强特性", sections[56])
        self.assertIn("未声明 (0)", _field(self.r, 66).value)      # 最大功率
        self.assertIn("未指定", _field(self.r, 67).value)          # 二级合规码

    def test_status_flags_and_page(self):
        self.assertIn("无置位", _field(self.r, 110).value)   # byte110=00, Data_Not_Ready=0
        self.assertIn("无标志置位", _field(self.r, 112).value)
        self.assertIn("无标志置位", _field(self.r, 116).value)
        self.assertIn("无 EQ", _field(self.r, 114).value)
        self.assertIn("无加重", _field(self.r, 115).value)
        self.assertIn("页 00h/01h (默认)", _field(self.r, 127).value)


class Test512External(unittest.TestCase):
    """外部校准 512B: 恒等校准 → 换算结果与内部量纲一致; 非恒等 → 多项式生效。"""

    def test_identity_calibration_matches_internal(self):
        r = parse_bytes(make_512b_external(rx1=1.0), source="512-ext-identity")
        self.assertEqual(r.summary.calibration, "外部校准")
        # A0h byte92 已改 → CC_EXT 重算后仍应通过
        by_name = {c.name: c for c in r.checksums}
        self.assertTrue(by_name["CC_EXT"].valid)
        self.assertTrue(by_name["CC_DMI"].valid)
        # 校准常数区域按 Table 9-6 解读
        sections = {f.addr: f.section for f in r.fields if f.page == "A2h"}
        self.assertIn("外部校准常数", sections[56])
        # 恒等校准: 诊断换算结果与内部校准相同
        cases = [
            (96, "25.000 °C"),
            (98, "3.3000 V"),
            (100, "40.000 mA"),
            (102, "0.8000 mW"),
            (104, "0.3000 mW"),
        ]
        for addr, expect in cases:
            self.assertIn(expect, _field(r, addr).value,
                          f"恒等校准下 A2h 字节 {addr} 换算错误")
        # 门限同样经校准换算
        self.assertIn("40.000 °C", _field(r, 0).value)

    def test_rx_polynomial_scaling(self):
        """Rx_PWR(1)=2.0 → RX 功率翻倍 (0.30 mW 原始值 → 0.60 mW)。"""
        r = parse_bytes(make_512b_external(rx1=2.0), source="512-ext-poly")
        self.assertIn("0.6000 mW", _field(r, 104).value)
        # TX 功率不受 Rx 多项式影响
        self.assertIn("0.8000 mW", _field(r, 102).value)

    def test_cal_constant_decoding(self):
        r = parse_bytes(make_512b_external(rx1=1.0), source="512-ext-raw")
        # Rx_PWR(1) = 1.0f = 3F 80 00 00
        rx1 = _field(r, 68)
        self.assertEqual(rx1.raw, bytes.fromhex("3F800000"))
        # 斜率 u8.8 = 0x0100 = 1.0
        slope = _field(r, 84)
        self.assertEqual(slope.raw, b"\x01\x00")
        self.assertEqual(slope.value, "1")


class TestBoundaries(unittest.TestCase):
    def test_129_bytes(self):
        r = parse_bytes(load_sample() + b"\x00", source="129")
        self.assertEqual(r.layout_code, "A0_LOWER_128")
        self.assertTrue(any("非标准" in w for w in r.warnings))

    def test_513_bytes(self):
        from tests.fixtures import make_a2_page
        data = load_sample() + b"\x00" * 128 + make_a2_page() + b"\xAB"
        r = parse_bytes(data, source="513")
        self.assertEqual(r.layout_code, LAYOUT_A0_A2)
        self.assertTrue(any("仅分析前 512 字节" in w for w in r.warnings))

    def test_ambiguous_256b(self):
        """256B 但后半是 A2h 低半页 (CC_DMI 吻合) → 给出布局歧义警告。"""
        r = parse_bytes(make_256b_ambiguous(), source="ambiguous")
        self.assertEqual(r.layout_code, "A0_FULL_256")
        self.assertTrue(any("也可能是" in w for w in r.warnings))

    def test_plain_256b_no_ambiguity_warning(self):
        r = parse_bytes(make_256b(), source="plain256")
        self.assertFalse(any("也可能是" in w for w in r.warnings))

    def test_a0_fields_unchanged_in_512b(self):
        r = parse_bytes(make_512b_internal(), source="512i")
        self.assertIn("JTOP", r.summary.vendor)
        self.assertIn("740-084666", _a0_field(r, 96).value)


if __name__ == "__main__":
    unittest.main()
