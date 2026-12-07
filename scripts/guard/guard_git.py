"""在指定目录执行 git 并取回输出。护栏的各个脚本共用这一个入口。

输出一律按 UTF-8 解码，不看系统语言设置：钩子运行时的环境变量常常是空的，
按系统设置解码会把中文文件名弄成乱码，甚至直接报错，钩子就静默失效了。
"""
from __future__ import annotations

import os
import subprocess
from typing import List, Optional


class GitError(RuntimeError):
    pass


def run_git(cwd, args: List[str], input_text: Optional[str] = None, timeout: Optional[float] = None) -> str:
    result = subprocess.run(
        ['git', *args],
        cwd=str(cwd),
        input=input_text.encode('utf-8') if input_text is not None else None,
        stdin=None if input_text is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )
    if result.returncode != 0:
        message = result.stderr.decode('utf-8', 'replace').strip()
        raise GitError(f'git {" ".join(args)} 失败：{message}')
    return result.stdout.decode('utf-8', 'replace')


def try_git(cwd, args: List[str]) -> Optional[str]:
    """失败时返回 None（例如目录不是 git 仓库、提交不存在），由调用方决定怎么办"""
    try:
        return run_git(cwd, args).strip()
    except (GitError, OSError):
        return None


def common_dir(path) -> Optional[str]:
    """仓库存放处（git 公共目录）的真实路径。

    主目录和它另开的 worktree 指向同一处，按它认「是不是同一个仓库」。不是 git 仓库返回 None。
    先用 --path-format=absolute（git 2.31 起才有）；老 git 不认，就自己把相对路径接到目录上。
    """
    if not os.path.isdir(str(path)):
        return None
    found = try_git(path, ['rev-parse', '--path-format=absolute', '--git-common-dir'])
    if not found:
        found = try_git(path, ['rev-parse', '--git-common-dir'])
        if found and not os.path.isabs(found):
            found = os.path.join(str(path), found)
    return os.path.realpath(found) if found else None


def toplevel(path) -> Optional[str]:
    if not os.path.isdir(str(path)):
        return None
    found = try_git(path, ['rev-parse', '--show-toplevel'])
    return os.path.realpath(found) if found else None


def has_commit(cwd, rev: str) -> bool:
    return try_git(cwd, ['rev-parse', '--verify', '-q', f'{rev}^{{commit}}']) is not None


def current_branch(cwd) -> Optional[str]:
    """当前所在的分支名；游离状态（detached HEAD）返回 None。还没有任何提交时也返回分支名"""
    return try_git(cwd, ['symbolic-ref', '--short', '-q', 'HEAD']) or None


def empty_tree(cwd) -> str:
    """git 的空树：仓库还没有任何提交时，拿它当「上一个提交」。现算而不写死，SHA-256 仓库也对"""
    return run_git(cwd, ['hash-object', '-t', 'tree', os.devnull]).strip()


def split_z(output: str) -> List[str]:
    return [item for item in output.split('\0') if item]


def parse_name_status(output: str) -> List[dict]:
    """解析 --name-status -z：普通改动是「状态\\0路径\\0」，改名和复制是「R100\\0原路径\\0新路径\\0」。

    复制只在用户把 diff.renames 设成 copies 时出现，按新文件处理。
    返回 [{'status': 'A'|'M'|'D'|'R'|..., 'path': 新路径, 'old_path': 原路径或 None}]
    """
    tokens = split_z(output)
    entries = []
    i = 0
    while i < len(tokens):
        status = tokens[i]
        if status[0] in 'RC':
            if status[0] == 'R':
                entries.append({'status': 'R', 'old_path': tokens[i + 1], 'path': tokens[i + 2]})
            else:
                entries.append({'status': 'A', 'old_path': None, 'path': tokens[i + 2]})
            i += 3
        else:
            entries.append({'status': status[0], 'path': tokens[i + 1], 'old_path': None})
            i += 2
    return entries


def list_files(cwd, include_ignored: bool = False) -> List[str]:
    """仓库里的文件：已跟踪的 + 还没加进 git、也没被忽略的（本机检查时新文件也要查）。

    include_ignored：再加上被 .gitignore 忽略的（整个被忽略的目录只算一条，不展开），规则文件检查用——
    CLAUDE.local.md 这类文件通常被忽略，但照样会被 Claude Code 读到。
    """
    files = split_z(run_git(cwd, ['ls-files', '-z', '--cached', '--others', '--exclude-standard']))
    if include_ignored:
        ignored = run_git(cwd, ['ls-files', '-z', '--others', '--ignored', '--exclude-standard', '--directory'])
        files += [path for path in split_z(ignored) if not path.endswith('/')]
    seen = set()
    result = []
    for path in files:
        if path not in seen and os.path.isfile(os.path.join(str(cwd), path)):
            seen.add(path)
            result.append(path)
    return result
