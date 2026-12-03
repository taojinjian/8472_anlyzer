# -*- coding: utf-8 -*-
"""校验和计算与验证。

SFF-8472 规则(§8.2 / §8.12 / §9.7):
  CC_BASE : A0h 字节 63 = 字节 0-62 之和的低 8 位
  CC_EXT  : A0h 字节 95 = 字节 64-94 之和的低 8 位
  CC_DMI  : A2h 字节 95 = 字节 0-94 之和的低 8 位
            (规范定义为模块启动时、增强控制寄存器 71-74 修改前的快照,
             写码文件可能合法失配 → 调用方降级为警告而非错误)
"""

from __future__ import annotations

from .model import ChecksumResult


def sum8(data: bytes) -> int:
    """8 位累加校验和: 字节求和取低 8 位。"""
    return sum(data) & 0xFF


def _validate(name: str, page: str, addr: int, data: bytes, page_bytes: bytes,
              stored_at: int) -> ChecksumResult:
    stored = page_bytes[stored_at]
    computed = sum8(data)
    return ChecksumResult(
        name=name,
        page=page,
        addr=stored_at,
        stored=stored,
        computed=computed,
        valid=(stored == computed),
        covers=f"{page} 字节 {addr}-{addr + len(data) - 1} "
               f"(0x{addr:02X}-0x{addr + len(data) - 1:02X})",
    )


def validate_a0(a0: bytes) -> list[ChecksumResult]:
    """验证 A0h 页的两个校验和(CC_BASE / CC_EXT)。"""
    return [
        _validate("CC_BASE", "A0h", 0, a0[0:63], a0, 63),
        _validate("CC_EXT", "A0h", 64, a0[64:95], a0, 95),
    ]


def validate_a2(a2: bytes) -> ChecksumResult:
    """验证 A2h 页校验和 CC_DMI(附规范性说明)。"""
    result = _validate("CC_DMI", "A2h", 0, a2[0:95], a2, 95)
    result.note = ("规范定义为模块启动时(增强控制寄存器字节 71-74 修改前)的快照; "
                   "修改过这些寄存器的写码文件可能合法失配")
    return result


def make_checksum(a0: bytes, a2: bytes | None = None) -> dict[str, int]:
    """按写码需要计算三个校验和(本工具只读不写, 供测试构造数据用)。"""
    out = {"CC_BASE": sum8(a0[0:63]), "CC_EXT": sum8(a0[64:95])}
    if a2 is not None:
        out["CC_DMI"] = sum8(a2[0:95])
    return out
