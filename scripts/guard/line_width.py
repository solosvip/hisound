"""代码行宽规则的唯一实现（AGENTS.md B 段）。

规则：新写或改动的源码行不得超过上限（默认 160 个字符）。只查这次加进来的行，原有的长行不动就不拦，改到它就得排短。
为什么：把很多代码压进一行，行数规则就拦不住，人和 AI 也读不了、改不了。
放过的只有拆不开的长串：网址、data: 数据、很长的编码串（哈希、base64 之类）。
和行数检查同时跑：git 提交前检查、提交前拷问、CI 检查入口都调这里。数字在 scripts/guard/guard.json。
"""
from __future__ import annotations

import re
from typing import List, NamedTuple, Optional

import guard_config
from guard_git import empty_tree, has_commit, run_git, split_z

_UNSPLITTABLE = re.compile(r'(?:https?://|data:)\S{40,}|[A-Za-z0-9+/=_-]{80,}')


class WideLine(NamedTuple):
    path: str
    line: int
    width: int


def line_width(text: str) -> int:
    """按字符数算（一个汉字算一个），和编辑器状态栏里的「列」一致"""
    return len(text[:-1] if text.endswith('\r') else text)


def is_too_wide(text: str, limit: int) -> bool:
    return line_width(text) > limit and not _UNSPLITTABLE.search(text)


def find_wide_lines(cwd, staged: bool = False, base: str = '', config=None) -> List[WideLine]:
    """找出加进来的超宽行。两种口径：

    - staged=True：暂存区对比上一个提交（git 提交前检查、提交前拷问）
    - base=提交：工作区对比这个提交，含还没加进 git 的新文件（CI）
    """
    config = config or guard_config.load()
    if staged:
        diff_args = ['--cached', 'HEAD' if has_commit(cwd, 'HEAD') else empty_tree(cwd)]
    else:
        diff_args = [base if base and has_commit(cwd, base) else empty_tree(cwd)]
    # 前缀写明 a/ b/：用户全局配置里设了 diff.noprefix 或 diff.mnemonicPrefix 时，git 给的前缀会变，路径就认错了
    diff = run_git(cwd, ['-c', 'core.quotePath=false', 'diff', '-U0', '--no-color', '--no-ext-diff', '--no-textconv', '-M',
                         '--src-prefix=a/', '--dst-prefix=b/', *diff_args])
    added = parse_added_lines(diff)
    if not staged:
        for path in split_z(run_git(cwd, ['ls-files', '--others', '--exclude-standard', '-z'])):
            if not config.is_source(path):
                continue
            try:
                with open(f'{cwd}/{path}', 'rb') as handle:
                    text = handle.read().decode('utf-8', 'replace')
            except OSError:
                continue
            added.extend((path, number, line) for number, line in enumerate(text.split('\n'), start=1))
    return [WideLine(path, number, line_width(text)) for path, number, text in added
            if config.is_source(path) and is_too_wide(text, config.line_width)]


def parse_added_lines(diff: str) -> List[tuple]:
    """读 git diff -U0 的输出，取出每一条加进来的行和它在新文件里的行号：[(路径, 行号, 内容)]"""
    added = []
    path: Optional[str] = None
    in_header = False
    number = 0
    for raw in diff.split('\n'):
        if raw.startswith('diff --git '):
            in_header = True
            path = None
        elif in_header and raw.startswith('+++ '):
            path = _target_path(raw[4:])
        elif raw.startswith('@@'):
            in_header = False
            match = re.search(r'\+(\d+)', raw)
            number = int(match.group(1)) if match else 0
        elif not in_header and path and raw.startswith('+'):
            added.append((path, number, raw[1:]))
            number += 1
    return added


def describe_wide_line(entry: WideLine) -> str:
    """「src/a.py 第 12 行：1552 个字符」"""
    return f'{entry.path} 第 {entry.line} 行：{entry.width} 个字符'


def rule_text(config=None) -> str:
    config = config or guard_config.load()
    return (f'规则：新写或改动的源码行不得超过 {config.line_width} 个字符（AGENTS.md B 段），网址、data: 数据、长编码串除外。\n'
            '把压在一行里的代码按正常写法分行（一个属性、一个参数、一条语句各占一行），不要靠删空格凑字数。')


def _target_path(text: str) -> Optional[str]:
    """「+++ b/路径」里的路径；删除的文件是 /dev/null。路径里有引号、制表符这类字符时 git 会加引号转义"""
    text = text.rstrip('\t')
    if text == '/dev/null':
        return None
    if text.startswith('"') and text.endswith('"'):
        text = _c_unquote(text[1:-1])
    return text[2:] if text.startswith('b/') else text


def _c_unquote(text: str) -> str:
    """还原 git 的 C 风格转义（\\t \\n \\" \\\\ 和 \\ooo 八进制字节）"""
    out = bytearray()
    i = 0
    simple = {'a': 7, 'b': 8, 't': 9, 'n': 10, 'v': 11, 'f': 12, 'r': 13, '"': 34, '\\': 92}
    while i < len(text):
        ch = text[i]
        if ch == '\\' and i + 1 < len(text):
            nxt = text[i + 1]
            if nxt in simple:
                out.append(simple[nxt])
                i += 2
                continue
            if re.fullmatch(r'[0-7]{3}', text[i + 1:i + 4] or ''):
                out.append(int(text[i + 1:i + 4], 8))
                i += 4
                continue
        out.extend(ch.encode('utf-8'))
        i += 1
    return out.decode('utf-8', 'replace')
