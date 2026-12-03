# -*- coding: utf-8 -*-
"""开发辅助: 用 pypdf 按阅读顺序提取 PDF 指定页的文本。

用法:
    python tools/pdf_text.py <pdf路径> <起始页> [结束页]

页码为 1-based; 省略结束页则只提取起始页。
"""
import sys
from pathlib import Path

from pypdf import PdfReader


def main() -> None:
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    pdf_path = sys.argv[1]
    start = int(sys.argv[2])
    end = int(sys.argv[3]) if len(sys.argv) > 3 else start

    reader = PdfReader(pdf_path)
    n = len(reader.pages)
    if not (1 <= start <= end <= n):
        print(f"页码范围错误: {start}-{end}, 全文共 {n} 页")
        sys.exit(2)

    out = sys.stdout
    try:
        out.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    # 默认按阅读顺序提取(计划已验证: layout 模式会使码值列错位, 勿用)
    for i in range(start, end + 1):
        text = reader.pages[i - 1].extract_text() or ""
        print(f"\n{'='*30} 第 {i} 页 {'='*30}")
        print(text)


if __name__ == "__main__":
    main()
