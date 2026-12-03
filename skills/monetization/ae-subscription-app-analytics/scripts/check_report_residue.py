#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Final gate on leftover report placeholders.

Read the placeholder literals from the template and look for the same tokens
in the rendered prose and tables. Keep fenced examples and SQL parameters
outside this check so that literal braces can appear in a query log.

Usage:
    python3 scripts/check_report_residue.py \
        --template references/templates/report_template.md \
        --report <workspace>/final_report.md

Exit codes: 0 = no residue; 1 = residue found.
"""

import argparse
import os
import re
import sys
from collections import Counter

PLACEHOLDER = re.compile(r"(?<![\\$\{])(?:\{\{[^{}\r\n]+\}\}|\{[^{}\r\n]+\})(?!\})")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def iter_placeholders(text):
    """Yield report tokens outside fenced code blocks."""
    fence = None
    for line in text.splitlines():
        marker = FENCE.match(line)
        if fence is not None:
            if marker:
                run, trailing = marker.groups()
                if run[0] == fence[0] and len(run) >= len(fence) and not trailing.strip():
                    fence = None
            continue
        if marker:
            run, trailing = marker.groups()
            if run[0] == "~" or "`" not in trailing:
                fence = run
                continue
        yield from PLACEHOLDER.findall(line)


def extract_placeholders(path):
    with open(path, "r", encoding="utf-8") as handle:
        return sorted(set(iter_placeholders(handle.read())))


def find_residue(report_text, placeholders):
    """Return [(placeholder, occurrences)], sorted by occurrence count descending."""
    counts = Counter(iter_placeholders(report_text))
    hits = [(token, counts[token]) for token in placeholders if counts[token]]
    hits.sort(key=lambda pair: (-pair[1], pair[0]))
    return hits


def main():
    parser = argparse.ArgumentParser(description="报告占位符残留终检")
    parser.add_argument("--template", required=True, help="报告模板路径")
    parser.add_argument("--report", required=True, help="待检查的 final_report.md")
    args = parser.parse_args()

    if not os.path.isfile(args.report):
        print("报告不存在：{}".format(args.report), file=sys.stderr)
        return 1

    placeholders = extract_placeholders(args.template)
    if not placeholders:
        print(
            "⚠️ 模板里没抽到任何 {…} 占位符 —— 模板结构可能变了，"
            "请人工确认这份检查是否仍然有效。",
            file=sys.stderr,
        )
        return 1

    with open(args.report, "r", encoding="utf-8") as handle:
        report_text = handle.read()

    residue = find_residue(report_text, placeholders)
    total = sum(count for _, count in residue)

    print("模板占位符种类：{} 种".format(len(placeholders)))
    if not residue:
        print("PASS: 未发现占位符残留 -> {}".format(args.report))
        return 0

    print("FAIL: 发现 {} 处占位符残留：".format(total))
    for token, count in residue:
        print("  {} × {}".format(token, count))
    print("\n未替换的占位符会被客户直接看到。请回到 7.2 补齐这些位置；"
          "确实拿不到数据的填 `—`，不要留占位符，也不要用 0 代替。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
