"""文件行数规则的唯一实现（AGENTS.md B 段「行数是硬底线」一条）。

规则：任何源码文件不得超过上限（默认 900 行）；已经超过「只许变短线」（默认 500 行）的文件只许变短；
新文件只受上限约束（新文件过了 500 行是否该拆，交给提交前拷问去问 AI，机器不替它判断）。
用户同意的例外：提交说明里写一行「行数例外：原因」，对比基准提交（CI）时放过那个提交改到的文件。
git 提交前检查、提交前拷问钩子、CI 检查入口都调这里，规则只写这一份。数字在 scripts/guard/guard.json。
"""
from __future__ import annotations

import os
import re
import subprocess
from typing import Dict, List, NamedTuple, Optional, Set

import guard_config
from guard_git import empty_tree, has_commit, list_files, parse_name_status, run_git, split_z

EXEMPT_MARK = re.compile(r'^行数例外[:：]\s*\S', re.MULTILINE)


class Change(NamedTuple):
    path: str
    old_path: Optional[str]
    before: Optional[int]   # 改前行数；新文件为 None
    after: int


class Violation(NamedTuple):
    change: Change
    reason: str


def count_lines(data: bytes) -> int:
    """和编辑器显示的行数一致：末尾有没有换行都不多算一行"""
    if not data:
        return 0
    return data.count(b'\n') + (0 if data.endswith(b'\n') else 1)


def resolve_base(cwd, base: str) -> str:
    """把基准（提交号、分支名）认成提交；全是 0（新分支第一次推送时 GitHub 给的）当作没给，返回空串"""
    if not base or set(base) == {'0'}:
        return ''
    if not has_commit(cwd, base):
        raise ValueError(f'找不到要对比的基准提交：{base}（CI 里检出代码时要带 fetch-depth: 0）')
    return base


def collect_changes(cwd, staged: bool = False, base: str = '', config=None) -> List[Change]:
    """列出改动过的源码文件，以及每个文件改前、改后的行数。两种口径：

    - staged=True：暂存区对比上一个提交（git 提交前检查、提交前拷问）
    - base=提交：工作区对比这个提交，含还没加进 git 的新文件（CI；CI 里工作区就是要合并的结果）
    改名的文件按原文件比，删掉的文件不算。
    """
    config = config or guard_config.load()
    if staged:
        base_rev = 'HEAD' if has_commit(cwd, 'HEAD') else empty_tree(cwd)
        diff_args = ['--cached', base_rev]
    else:
        base_rev = base if base and has_commit(cwd, base) else empty_tree(cwd)
        diff_args = [base_rev]
    entries = parse_name_status(run_git(cwd, ['diff', '--name-status', '-z', '-M', '--no-ext-diff', *diff_args]))
    if not staged:
        for path in split_z(run_git(cwd, ['ls-files', '--others', '--exclude-standard', '-z'])):
            entries.append({'status': 'A', 'path': path, 'old_path': None})

    changes = []
    for entry in entries:
        if entry['status'] == 'D' or not config.is_source(entry['path']):
            continue
        before_path = None if entry['status'] == 'A' else (entry['old_path'] or entry['path'])
        before = _read_blob(cwd, f'{base_rev}:{before_path}') if before_path else None
        if staged:
            after = _read_blob(cwd, f':{entry["path"]}')
        else:
            after = _read_file(cwd, entry['path'])
        if after is None:
            continue
        changes.append(Change(entry['path'], entry['old_path'], None if before is None else count_lines(before), count_lines(after)))
    return changes


def find_violations(changes: List[Change], config=None) -> List[Violation]:
    config = config or guard_config.load()
    limit, shrink_from = config.line_limit, config.shrink_only_from
    violations = []
    for change in changes:
        grew = change.before is None or change.after > change.before
        if change.after > limit and grew:
            violations.append(Violation(change, f'超过 {limit} 行上限'))
        elif change.before is not None and change.before > shrink_from and change.after > change.before:
            violations.append(Violation(change, f'已超过 {shrink_from} 行的文件只许变短'))
    return violations


def new_files_over_soft_line(changes: List[Change], config=None) -> List[Change]:
    """新写的文件超过「只许变短线」：机器放行，但要提醒先判断它是否只管一件事"""
    config = config or guard_config.load()
    return [c for c in changes if c.before is None and config.shrink_only_from < c.after <= config.line_limit]


def files_over_limit(cwd, config=None) -> List[Change]:
    """没有基准可比时的硬底线：仓库里所有源码文件，超过上限的都列出来"""
    config = config or guard_config.load()
    found = []
    for path in list_files(cwd):
        if config.is_source(path):
            data = _read_file(cwd, path)
            if data is not None and count_lines(data) > config.line_limit:
                found.append(Change(path, None, None, count_lines(data)))
    return found


def exempt_paths(cwd, base: str) -> Dict[str, str]:
    """base 之后的提交里，提交说明写了「行数例外：原因」的，它们改到的文件 → 那个提交的标题"""
    if not base:
        return {}
    exempt: Dict[str, str] = {}
    log = run_git(cwd, ['log', '--no-merges', '--format=%H%x00%B%x00', f'{base}..HEAD'])
    tokens = log.split('\0')
    for i in range(0, len(tokens) - 1, 2):
        commit, message = tokens[i].strip(), tokens[i + 1]
        if not commit or not EXEMPT_MARK.search(message):
            continue
        subject = message.strip().split('\n', 1)[0]
        touched: Set[str] = set(split_z(run_git(cwd, ['diff-tree', '--no-commit-id', '--name-only', '-r', '-z', '-M', commit])))
        for path in touched:
            exempt.setdefault(path, f'{commit[:7]} {subject}')
    return exempt


def describe_change(change: Change) -> str:
    """「src/a.py：600 → 640 行」「src/b.py（新文件）：120 行」「src/c.py（由 src/old.py 改名）：600 → 610 行」"""
    if change.before is None:
        return f'{change.path}（新文件）：{change.after} 行'
    renamed = f'（由 {change.old_path} 改名）' if change.old_path else ''
    return f'{change.path}{renamed}：{change.before} → {change.after} 行'


def rule_text(config=None) -> str:
    config = config or guard_config.load()
    return (f'规则：任何源码文件不得超过 {config.line_limit} 行；已超过 {config.shrink_only_from} 行的文件只许变短'
            '（AGENTS.md B 段）。\n先按职责拆开再提交；确需例外，先向用户说明原因与影响，取得明确同意后，'
            '在提交说明里写一行「行数例外：原因（用户已同意）」，并用 git commit --no-verify 提交。')


def _read_blob(cwd, spec: str) -> Optional[bytes]:
    result = subprocess.run(['git', 'cat-file', 'blob', spec], cwd=str(cwd), stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return result.stdout if result.returncode == 0 else None


def _read_file(cwd, path: str) -> Optional[bytes]:
    try:
        with open(os.path.join(str(cwd), path), 'rb') as handle:
            return handle.read()
    except OSError:
        return None
