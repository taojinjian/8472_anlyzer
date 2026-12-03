# -*- coding: utf-8 -*-
"""SFF-8472 写码文件解析库。

公共 API:
    parse_file(path)        → ParseResult
    parse_bytes(data)       → ParseResult
    build_report(result)    → str   (文本报告)
    to_json(result)         → str   (JSON)
"""

from .checksums import sum8, validate_a0, validate_a2
from .hexdump import hexdump
from .json_export import result_to_dict, to_json, write_json
from .model import ChecksumResult, Field, ModuleSummary, ParseResult
from .parser import LAYOUT_A0_128, LAYOUT_A0_256, LAYOUT_A0_A2, detect_layout, parse_bytes, parse_file
from .report import build_report, write_text

__version__ = "1.0.0"

__all__ = [
    "parse_file", "parse_bytes", "detect_layout",
    "build_report", "write_text",
    "to_json", "write_json", "result_to_dict",
    "hexdump", "sum8", "validate_a0", "validate_a2",
    "Field", "ChecksumResult", "ModuleSummary", "ParseResult",
    "LAYOUT_A0_128", "LAYOUT_A0_256", "LAYOUT_A0_A2",
    "__version__",
]
