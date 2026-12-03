# -*- coding: utf-8 -*-
"""经典 16 字节/行 HEX DUMP 输出。"""

from __future__ import annotations


def hexdump(data: bytes, base: int = 0, width: int = 16) -> str:
    """生成带 ASCII 侧栏的十六进制转储文本。

    base: 显示的起始地址 (页内偏移)。
    """
    lines: list[str] = []
    for i in range(0, len(data), width):
        chunk = data[i:i + width]
        addr = base + i
        hexs = " ".join(f"{b:02X}" for b in chunk)
        if len(chunk) < width:
            hexs += " " * (width * 3 - 1 - len(hexs))
        # 前 8 与后 8 字节间加宽
        if len(chunk) > 8:
            hexs = hexs[:8 * 3 - 1] + "  " + hexs[8 * 3 - 1:]
        ascii_part = "".join(chr(b) if 0x20 <= b <= 0x7E else "." for b in chunk)
        lines.append(f"{addr:04X}  {hexs}  |{ascii_part}|")
    return "\n".join(lines)
