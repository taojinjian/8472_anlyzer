# -*- coding: utf-8 -*-
"""机器可读 JSON 导出 (UTF-8, ensure_ascii=False)。"""

from __future__ import annotations

import json
from dataclasses import asdict

from .model import ParseResult
from .report import SPECS, TOOL_NAME, TOOL_VERSION


def result_to_dict(result: ParseResult) -> dict:
    """把 ParseResult 转为可 JSON 序列化的 dict。"""
    pages: dict[str, list[dict] | None] = {"A0h": None, "A2h": None}
    for page in ("A0h", "A2h"):
        fields = result.fields_of_page(page)
        if fields:
            pages[page] = [
                {
                    "section": f.section,
                    "address": f.addr,
                    "size": f.size,
                    "raw_hex": f.hex,
                    "field": f.name,
                    "value": f.value,
                    "note": f.note,
                    "kind": f.kind,
                }
                for f in fields
            ]

    return {
        "tool": {
            "name": TOOL_NAME,
            "version": TOOL_VERSION,
            "specs": SPECS,
        },
        "file": {
            "path": result.path or None,
            "name": result.source,
            "size": result.size,
            "sha256": result.sha256,
        },
        "layout": {
            "code": result.layout_code,
            "description": result.layout_desc,
        },
        "summary": asdict(result.summary),
        "checksums": [
            {
                "name": c.name,
                "page": c.page,
                "address": c.addr,
                "stored": f"{c.stored:02X}h",
                "computed": f"{c.computed:02X}h",
                "valid": c.valid,
                "covers": c.covers,
                "note": c.note,
            }
            for c in result.checksums
        ],
        "warnings": result.warnings,
        "pages": pages,
    }


def to_json(result: ParseResult, indent: int = 2) -> str:
    return json.dumps(result_to_dict(result), ensure_ascii=False, indent=indent)


def write_json(result: ParseResult, path: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(to_json(result))
