# -*- coding: utf-8 -*-
"""A0h 解码回归测试: 以真实样例的逐字段期望值为基准 (见计划 §测试基准)。"""

from __future__ import annotations

import unittest

from sff8472 import LAYOUT_A0_128, LAYOUT_A0_256, parse_bytes
from tests.fixtures import load_sample, make_256b


def _field(result, addr: int):
    hits = [f for f in result.fields if f.addr == addr and f.page == "A0h"]
    assert hits, f"未找到 A0h 字节 {addr}"
    return hits[0]


class TestLayout(unittest.TestCase):
    def test_too_small(self):
        with self.assertRaises(ValueError):
            parse_bytes(b"\x00" * 40)

    def test_128_layout(self):
        r = parse_bytes(load_sample())
        self.assertEqual(r.layout_code, LAYOUT_A0_128)
        self.assertIsNone(r.a2)

    def test_256_layout(self):
        r = parse_bytes(make_256b())
        self.assertEqual(r.layout_code, LAYOUT_A0_256)
        self.assertEqual(len(r.a0), 256)

    def test_256_nonzero_reserved(self):
        data = bytearray(make_256b())
        data[200] = 0xAA
        r = parse_bytes(bytes(data))
        f = _field(r, 128)
        self.assertEqual(f.value, "非零内容 (原样保留)")
        self.assertIsNotNone(f.note)


class TestSampleDecode(unittest.TestCase):
    """样例 25G-AOC-5-Juniper.bin 全字段期望值。"""

    @classmethod
    def setUpClass(cls):
        cls.r = parse_bytes(load_sample(), source="sample")

    def test_checksums(self):
        by_name = {c.name: c for c in self.r.checksums}
        self.assertTrue(by_name["CC_BASE"].valid)
        self.assertEqual(by_name["CC_BASE"].stored, 0xD8)
        self.assertTrue(by_name["CC_EXT"].valid)
        self.assertEqual(by_name["CC_EXT"].stored, 0x8E)
        self.assertNotIn("CC_DMI", by_name)       # 128B 文件无 A2h 页

    def test_identifier_bytes(self):
        self.assertIn("SFP/SFP+/SFP28", _field(self.r, 0).value)
        self.assertIn("2-wire 接口 ID", _field(self.r, 1).value)

    def test_connector_pigtail_anomaly(self):
        f = _field(self.r, 2)
        self.assertIn("光尾纤 (Optical Pigtail)", f.value)
        self.assertIsNotNone(f.note)
        self.assertIn("疑似误填", f.note)
        self.assertTrue(any("0Bh" in w and "LC" in w for w in self.r.warnings))

    def test_cable_detection(self):
        self.assertTrue(self.r.summary.is_cable)
        self.assertEqual(self.r.summary.cable_type, "有源线缆 (Active Cable)")
        f8 = _field(self.r, 8)
        self.assertIn("有源线缆", f8.value)

    def test_encoding_and_rate_path(self):
        self.assertIn("NRZ", _field(self.r, 11).value)
        f12 = _field(self.r, 12)
        self.assertIn("25.4 GBd", f12.value)
        self.assertIn("字节 66", f12.value)
        f66 = _field(self.r, 66)
        self.assertIn("25.75 GBd", f66.value)
        self.assertEqual(self.r.summary.nominal_rate_gbd, 25.75)
        f13 = _field(self.r, 13)
        self.assertIn("未指定", f13.value)

    def test_cable_lengths(self):
        f18 = _field(self.r, 18)
        self.assertIn("5 m", f18.value)
        self.assertIn("OM4 长度 = 50 m", f18.note)
        f19 = _field(self.r, 19)
        self.assertIn("0.1 m", f19.value)
        self.assertIn("5.1 m", f19.value)
        self.assertIn("OM3 长度 = 10 m", f19.note)
        self.assertEqual(self.r.summary.length_desc, "线缆长度 5.1 m")

    def test_cable_attenuation_bytes(self):
        self.assertIn("未知/未提供 (0 dB)", _field(self.r, 14).value)
        self.assertIn("未知/未提供 (0 dB)", _field(self.r, 15).value)

    def test_vendor_fields(self):
        self.assertEqual(self.r.summary.vendor, "JTOP")
        self.assertEqual(self.r.summary.part_number, "JTSFP28-25GAOC5")
        self.assertEqual(self.r.summary.serial, "JTA2026110017")
        self.assertIn("1.0", _field(self.r, 56).value)

    def test_ext_compliance(self):
        f = _field(self.r, 36)
        self.assertIn("100G AOC", f.value)
        self.assertIn("25GAUI C2M AOC", f.value)

    def test_oui(self):
        self.assertIn("未指定", _field(self.r, 37).value)

    def test_wavelength_field(self):
        f = _field(self.r, 60)
        self.assertIn("有源线缆规格位", f.value)
        self.assertIn("SFF-8431 附录 E", f.value)
        self.assertIn("FC-PI-4 附录 H", f.value)
        self.assertIsNotNone(f.note)
        self.assertIn("850 nm", f.note)       # 备选波长解读
        self.assertIn("保留位被置位", f.note)
        self.assertIsNone(self.r.summary.wavelength_nm)   # 线缆模式不取波长

    def test_options(self):
        f64 = _field(self.r, 64)
        self.assertIn("Retimer 或 CDR", f64.value)
        f65 = _field(self.r, 65)
        for text in ("TX_DISABLE", "TX_FAULT", "Rx_LOS"):
            self.assertIn(text, f65.value)
        self.assertNotIn("RATE_SELECT 功能已实现", f65.value.replace("软 RATE_SELECT", ""))

    def test_sn_and_date(self):
        self.assertIn("JTA2026110017", _field(self.r, 68).value)
        f = _field(self.r, 84)
        self.assertIn("2026-11-26", f.value)
        self.assertIn("批次: 空", f.value)

    def test_diag_type(self):
        f92 = _field(self.r, 92)
        self.assertIn("DDM", f92.value)
        self.assertIn("内部校准", f92.value)
        self.assertIn("平均功率", f92.value)
        self.assertEqual(self.r.summary.calibration, "内部校准")
        f93 = _field(self.r, 93)
        for text in ("告警/警告标志", "软 TX_DISABLE", "软 TX_FAULT", "软 RX_LOS"):
            self.assertIn(text, f93.value)
        f94 = _field(self.r, 94)
        self.assertIn("Rev 12.3", f94.value)
        self.assertEqual(self.r.summary.rev_compliance, "Rev 12.3")

    def test_vendor_specific_area(self):
        f = _field(self.r, 96)
        self.assertIn("740-084666 REV 01", f.value)

    def test_summary_misc(self):
        self.assertIn("SFP/SFP+/SFP28", self.r.summary.identifier)
        self.assertEqual(self.r.size, 128)
        self.assertEqual(len(self.r.sha256), 64)

    def test_tampered_checksum_fails(self):
        bad = bytearray(load_sample())
        bad[10] ^= 0x01
        r = parse_bytes(bytes(bad))
        by_name = {c.name: c for c in r.checksums}
        self.assertFalse(by_name["CC_BASE"].valid)
        self.assertTrue(any("CC_BASE 校验失败" in w for w in r.warnings))

    def test_256b_fields_match_128b(self):
        """256B 文件的 A0h 解码结果应与 128B 完全一致 (校验和覆盖区不变)。"""
        r128 = parse_bytes(load_sample())
        r256 = parse_bytes(make_256b())
        for f128 in r128.fields:
            f256 = _field(r256, f128.addr)
            self.assertEqual(f128.value, f256.value,
                             f"字节 {f128.addr} 解码不一致")
            self.assertEqual(f128.note, f256.note)
        for c in r256.checksums:
            self.assertTrue(c.valid)


if __name__ == "__main__":
    unittest.main()
