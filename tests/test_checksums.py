# -*- coding: utf-8 -*-
"""校验和模块测试: 样例真实值 + 篡改反例 + CC_DMI 合成值。"""

from __future__ import annotations

import unittest

from sff8472 import sum8, validate_a0, validate_a2
from tests.fixtures import load_sample, make_a2_page


class TestSampleChecksums(unittest.TestCase):
    def setUp(self):
        self.a0 = load_sample()

    def test_sum8_basic(self):
        self.assertEqual(sum8(b""), 0)
        self.assertEqual(sum8(b"\xFF" * 3), 0xFD)   # 255*3=765, &0xFF=0xFD
        self.assertEqual(sum8(bytes(range(64))), 2016 & 0xFF)  # 0..63 之和=2016=0x7E0

    def test_cc_base_sample(self):
        results = {r.name: r for r in validate_a0(self.a0)}
        cc = results["CC_BASE"]
        self.assertEqual(cc.stored, 0xD8)
        self.assertEqual(cc.computed, 0xD8)
        self.assertTrue(cc.valid)
        self.assertEqual(cc.page, "A0h")
        self.assertEqual(cc.addr, 63)

    def test_cc_ext_sample(self):
        results = {r.name: r for r in validate_a0(self.a0)}
        cc = results["CC_EXT"]
        self.assertEqual(cc.stored, 0x8E)
        self.assertEqual(cc.computed, 0x8E)
        self.assertTrue(cc.valid)
        self.assertEqual(cc.addr, 95)

    def test_tamper_byte0_breaks_cc_base(self):
        bad = bytearray(self.a0)
        bad[0] ^= 0x01
        results = {r.name: r for r in validate_a0(bytes(bad))}
        self.assertFalse(results["CC_BASE"].valid)
        self.assertTrue(results["CC_EXT"].valid)   # CC_EXT 覆盖区不受影响

    def test_tamper_byte90_breaks_cc_ext(self):
        bad = bytearray(self.a0)
        bad[90] ^= 0x01
        results = {r.name: r for r in validate_a0(bytes(bad))}
        self.assertFalse(results["CC_EXT"].valid)
        self.assertTrue(results["CC_BASE"].valid)


class TestCCDMI(unittest.TestCase):
    def test_synthetic_cc_dmi_valid(self):
        a2 = make_a2_page()
        result = validate_a2(a2)
        self.assertTrue(result.valid)
        self.assertEqual(result.stored, result.computed)
        self.assertEqual(result.addr, 95)
        # 规范性说明必须附带
        self.assertIsNotNone(result.note)
        self.assertIn("启动时", result.note)

    def test_cc_dmi_tamper(self):
        a2 = bytearray(make_a2_page())
        a2[10] ^= 0x40
        result = validate_a2(bytes(a2))
        self.assertFalse(result.valid)


if __name__ == "__main__":
    unittest.main()
