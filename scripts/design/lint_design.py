#!/usr/bin/env python3
"""用 Google 官方工具（@google/design.md，版本钉死）查 DESIGN.md：格式、引用、每个零件的文字对比度。

用法：python3 scripts/design/lint_design.py [DESIGN.md 的路径]
为什么包一层：官方工具把「对比度不到 4.5:1」算成警告，有警告时退出码仍是 0，检查入口会放过去。
这里有错误或警告都算没通过（退出码 1）；「提示」级别的只是统计，不算。
要联网下载工具（npx），所以只在 GitHub 检查里跑；升级工具版本改 VERSION，先在 DESIGN.md 上跑一遍再提交。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
VERSION = '0.4.0'


def judge(report: dict) -> tuple[bool, list[str]]:
    """官方工具的 JSON 报告 → (通过没有, 要列出来的问题)。"""
    bad = [f for f in report.get('findings', []) if f.get('severity') in ('error', 'warning')]
    lines = [f'{"错误" if f["severity"] == "error" else "警告"}｜{f.get("path", "")}：{f.get("message", "")}' for f in bad]
    return not bad, lines


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    design = Path(argv[0]) if argv else ROOT / 'DESIGN.md'
    try:
        result = subprocess.run(['npx', '-y', f'@google/design.md@{VERSION}', 'lint', str(design)],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(ROOT))
    except OSError as error:
        print(f'官方工具没法运行（要先装 Node.js，带 npx）：{error}', file=sys.stderr)
        return 1
    try:
        report = json.loads(result.stdout.decode('utf-8'))
    except ValueError:
        print('官方工具没给出报告：\n' + result.stderr.decode('utf-8', 'replace')[-2000:], file=sys.stderr)
        return 1
    ok, lines = judge(report)
    for line in lines:
        print(line)
    if not ok:
        print(f'DESIGN.md 没通过官方检查（{len(lines)} 处）', file=sys.stderr)
        return 1
    print(f'DESIGN.md 通过官方检查（@google/design.md {VERSION}）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
