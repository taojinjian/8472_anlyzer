# -*- coding: utf-8 -*-
"""命令行入口 — 证明核心库可独立于 GUI 使用。

用法:
    python cli.py <写码文件> [--txt 输出.txt] [--json 输出.json] [-q]

不带 --txt/--json 时在终端打印文本报告。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="SFF-8472 写码文件分析器 (命令行版)")
    parser.add_argument("file", help="写码文件路径 (.bin)")
    parser.add_argument("--txt", metavar="PATH", help="文本报告输出路径")
    parser.add_argument("--json", metavar="PATH", help="JSON 输出路径")
    parser.add_argument("-q", "--quiet", action="store_true",
                        help="不在终端打印报告 (仅写文件)")
    args = parser.parse_args(argv)

    # Windows 控制台默认 GBK, 先切 UTF-8 避免中文 UnicodeEncodeError
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    from sff8472 import parse_file, to_json, write_json, write_text

    path = Path(args.file)
    if not path.is_file():
        print(f"错误: 文件不存在 — {path}", file=sys.stderr)
        return 2

    try:
        result = parse_file(path)
    except ValueError as exc:
        print(f"无法分析: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        from sff8472 import build_report
        print(build_report(result))

    if args.txt:
        write_text(result, args.txt)
        print(f"文本报告已保存: {args.txt}", file=sys.stderr)
    if args.json:
        write_json(result, args.json)
        print(f"JSON 已保存: {args.json}", file=sys.stderr)
    if args.quiet and not (args.txt or args.json):
        # -q 且无输出目标: 至少打印一句结果
        ck = ", ".join(f"{c.name}={'OK' if c.valid else 'FAIL'}" for c in result.checksums)
        print(f"{path.name}: {result.layout_desc}; {ck}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
