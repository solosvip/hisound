#!/usr/bin/env python3
"""hiSound 检查入口：一条命令跑全部检查（GitHub 上每个 PR 自动跑，本机也可以手动跑）。

用法：python3 scripts/check.py [--base <git 提交号>]
  --base  用来比较「超过 500 行的文件只许变短」的基准提交（PR 的目标分支）；不给就只提醒、不比较。
检查项：① 文件行数  ② 文档登记  ③ 规则文件  ④ 自动测试
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_EXT = {'.py', '.js', '.html', '.css', '.swift', '.sh'}
DOC_EXT = {'.md', '.txt', '.rst', '.pdf', '.docx'}
HARD, SOFT = 900, 500                       # 任何源码文件不得超过 900 行；超过 500 行的只许变短
DOC_OK = [r'README\.md', r'AGENTS\.md', r'版本管理\.md', r'CONTEXT\.md', r'todolist\.md', r'DESIGN\.md',
          r'docs/adr/.+\.md', r'docs/agents/.+\.md', r'docs/验收/.+', r'docs/事故档案\.md']   # 文档地图（AGENTS.md D 段）
FORBIDDEN_RULE_FILES = {'CLAUDE.md', 'CLAUDE.local.md'}
AGENTS_LIMIT = 32 * 1024


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True)


def repo_files():
    r = git('ls-files', '-z', '--cached', '--others', '--exclude-standard')
    if r.returncode != 0:
        sys.exit('检查必须在 git 仓库里运行（读不到文件清单）：' + r.stderr.strip())     # 读不到清单就别假装通过
    return [f for f in r.stdout.split('\0') if f and (ROOT / f).is_file()]


def count_lines(data: bytes) -> int:
    return data.count(b'\n') + (1 if data and not data.endswith(b'\n') else 0)


def check_lines(files, base):
    errs, notes = [], []
    for f in files:
        if Path(f).suffix not in SRC_EXT:
            continue
        n = count_lines((ROOT / f).read_bytes())
        if n > HARD:
            errs.append(f'{f}：{n} 行，超过 {HARD} 行的硬底线，必须拆分')
        elif n > SOFT:
            before = git('show', f'{base}:{f}') if base else None
            if before is not None and before.returncode == 0:
                old = count_lines(before.stdout.encode())
                if n > old:
                    errs.append(f'{f}：{n} 行，比基准多了 {n - old} 行；超过 {SOFT} 行的文件只许变短')
                    continue
            notes.append(f'{f}：{n} 行，超过 {SOFT} 行，之后只许变短；新文件超过 {SOFT} 行要先判断是否只管一件事')
    return errs, notes


def check_docs(files):
    errs = []
    for f in files:
        if Path(f).suffix in DOC_EXT and not any(re.fullmatch(p, f) for p in DOC_OK):
            errs.append(f'{f}：不在文档地图里（见 AGENTS.md D 段）；先登记文档类别再建文件')
    return errs


def check_rules(files):
    errs, total = [], 0
    for f in files:
        name = Path(f).name
        if name in FORBIDDEN_RULE_FILES or f == '.claude/CLAUDE.md':
            errs.append(f'{f}：项目里不能放这个文件，规则只写在 AGENTS.md')
        if name == 'AGENTS.md':
            total += (ROOT / f).stat().st_size
    if total > AGENTS_LIMIT:
        errs.append(f'AGENTS.md 合计 {total} 字节，超过 {AGENTS_LIMIT}（Codex 只读前 32KB）')
    return errs


def check_tests():
    r = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'], cwd=ROOT, capture_output=True, text=True)
    tail = (r.stderr or r.stdout).strip().splitlines()[-80:]               # 失败时要看到是哪条测试、为什么，所以多留一些行
    ran = next((l for l in tail if l.startswith('Ran ')), '')
    return ([] if r.returncode == 0 else ['自动测试没通过：\n    ' + '\n    '.join(tail)]), ([ran] if ran and r.returncode == 0 else [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='')
    base = ap.parse_args().base or None
    files = repo_files()
    failed = False
    for title, (errs, notes) in [('文件行数', check_lines(files, base)), ('文档登记', (check_docs(files), [])),
                                 ('规则文件', (check_rules(files), [])), ('自动测试', check_tests())]:
        print(f"{'✗' if errs else '✓'} {title}")
        for n in notes:
            print(f'    提醒：{n}')
        for e in errs:
            print(f'    {e}')
        failed = failed or bool(errs)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
