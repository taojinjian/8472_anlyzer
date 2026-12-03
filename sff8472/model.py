# -*- coding: utf-8 -*-
"""数据模型: 解析结果的统一结构, 报告/JSON/GUI 共用。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Field:
    """一个字段(或一个字节区)的解码结果。

    page    : 所属页 "A0h" / "A2h"
    addr    : 页内起始地址
    size    : 字节数
    raw     : 原始字节
    name    : 双语字段名, 如 "标识符 (Identifier)"
    value   : 解码结果文本(可含多行, 主解读 + 备选解读)
    note    : 异常/歧义提示(GUI 橙色显示); 无则 None
    section : 报告分组标题
    kind    : code|bits|ascii|u16|s16|float|u8_8|raw|vendor|reserved|checksum
    """

    page: str
    addr: int
    size: int
    raw: bytes
    name: str
    value: str
    note: str | None = None
    section: str = ""
    kind: str = "code"

    @property
    def hex(self) -> str:
        return " ".join(f"{b:02X}" for b in self.raw)


@dataclass
class ChecksumResult:
    """一个校验和的验证结果。"""

    name: str            # CC_BASE / CC_EXT / CC_DMI
    page: str
    addr: int
    stored: int
    computed: int
    valid: bool
    covers: str         # 如 "A0h 字节 0-62 (0x00-0x3E)"
    note: str | None = None

    @property
    def stored_hex(self) -> str:
        return f"{self.stored:02X}h"

    @property
    def computed_hex(self) -> str:
        return f"{self.computed:02X}h"


@dataclass
class ModuleSummary:
    """模块摘要(GUI 摘要行 / JSON summary)。"""

    identifier: str = ""
    is_cable: bool = False
    cable_type: str = ""                    # "有源线缆 (AOC)" / "无源线缆" / ""
    nominal_rate_gbd: float | None = None
    length_desc: str = ""
    wavelength_nm: int | None = None
    vendor: str = ""
    part_number: str = ""
    serial: str = ""
    date_code: str = ""
    calibration: str = ""                   # "内部校准"/"外部校准"/"无 DDM"/""
    rev_compliance: str = ""


@dataclass
class ParseResult:
    """一次完整解析的结果。"""

    source: str                             # 文件名或 "<memory>"
    path: str = ""                          # 完整路径(内存解析时为空)
    size: int = 0
    sha256: str = ""
    layout_code: str = ""                  # A0_LOWER_128 / A0_FULL_256 / A0_PLUS_A2_512
    layout_desc: str = ""
    a0: bytes | None = None
    a2: bytes | None = None
    fields: list[Field] = field(default_factory=list)
    checksums: list[ChecksumResult] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    summary: ModuleSummary = field(default_factory=ModuleSummary)

    def fields_of_page(self, page: str) -> list[Field]:
        return [f for f in self.fields if f.page == page]
