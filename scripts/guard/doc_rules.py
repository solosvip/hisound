"""文档登记检查和规则文件检查（AGENTS.md D 段）。纯函数：输入文件清单，输出报红的话。

文档登记：仓库里的文档类文件必须命中文档地图（scripts/guard/guard.json 的 doc_map），
否则报红——每类内容只有一个家，不许随手另起长期文档。
规则文件：项目里出现 CLAUDE.md、.claude/CLAUDE.md、CLAUDE.local.md 报红（路径上有任何一个，
Claude Code 就不再读 AGENTS.md）；所有 AGENTS.md 合计超过 32KB 报红（Codex 只读前 32KB，超出部分直接丢掉）。
"""
from __future__ import annotations

from typing import Callable, Iterable, List

import guard_config

AGENTS_LIMIT = 32 * 1024
_FORBIDDEN_NAMES = {'claude.md', 'claude.local.md'}


def unregistered_docs(paths: Iterable[str], config=None) -> List[str]:
    config = config or guard_config.load()
    problems = []
    for path in paths:
        if config.is_doc(path) and not config.doc_registered(path):
            problems.append(f'{path}：不在文档地图里。先在 AGENTS.md D 段文档地图登记，并同步 scripts/guard/guard.json 的 doc_map')
    return problems


def rule_file_problems(paths: Iterable[str], size_of: Callable[[str], int]) -> List[str]:
    """paths 要包含被 .gitignore 忽略的文件：CLAUDE.local.md 通常被忽略，但照样会被读到"""
    problems = []
    total = 0
    agents = []
    for path in paths:
        name = path.rsplit('/', 1)[-1]
        # 按不分大小写比：macOS 的磁盘默认不分大小写，claude.md 一样会被当成 CLAUDE.md 读到
        if name.lower() in _FORBIDDEN_NAMES:
            problems.append(f'{path}：项目里不能放这个文件（有它 Claude Code 就不再读 AGENTS.md），规则只写在 AGENTS.md')
        if name == 'AGENTS.md':
            agents.append(path)
            total += size_of(path)
    if total > AGENTS_LIMIT:
        problems.append(f'AGENTS.md 合计 {total} 字节（{"、".join(agents)}），超过 {AGENTS_LIMIT} 字节：'
                        'Codex 只读前 32KB，超出部分不报错、直接丢掉。把细节挪进文档地图里对应的文档，AGENTS.md 只留指向它的一句')
    return problems
