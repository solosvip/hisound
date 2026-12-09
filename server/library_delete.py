"""从库里物理删除（工单-004）。维护者定的真删除：不留副本、不进废纸篓；删之前由界面先让用户确认。

两个入口，都不认「音乐」还是「音效」，以后音效库直接用：
  remove_entry(库目录, 要删的东西)  只删库目录下面紧挨着的一层（一首歌的文件夹，或者库里的一个文件）。
      别的路径、替身（符号链接）、库目录本身一律拒绝；拒绝或者一个文件都没能动时，抛 DeleteRefused。
      文件夹先整个改名成隐藏的「.删除中-原名」（改名是一步完成的：要么没动，要么整个不在库里了），再删里面的文件。
      所以不会出现「删了一半、还当成一首歌留在库里」：删到一半出错时，这首已经不在库里，剩下的文件在那个隐藏文件夹里，
      返回一句说明；删干净了返回 None。
  record(记录文件, 库名, 删了什么, 名字)  在删除记录里追加一行：什么时候、哪个库、删了什么。只记名字，不存文件
另有 plain_error(磁盘报的错) 把错误变成给人看的一句话，改详情（song_details.py）也用它。
"""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

HIDDEN_PREFIX = '.删除中-'


class DeleteRefused(Exception):
    """没删：不在允许删的范围里，或者磁盘不让动。一个文件都没动。"""


def plain_error(e: OSError) -> str:
    """磁盘报的错 → 给人看的一句话（不带完整路径和英文原文）。"""
    if isinstance(e, PermissionError):
        return '没有权限（文件可能正被别的程序占用，或者被锁定了）'
    if isinstance(e, FileNotFoundError):
        return '已经不在了'
    return f'磁盘报错（{e.strerror or type(e).__name__}）'


def remove_entry(root: Path, entry: Path) -> str | None:
    if entry.is_symlink():
        raise DeleteRefused(f'「{entry.name}」是替身（符号链接），不删')
    if not entry.exists():
        raise DeleteRefused(f'「{entry.name}」已经不在了')
    if entry.resolve().parent != root.resolve():
        raise DeleteRefused(f'「{entry.name}」不在库目录下面紧挨着的一层，不删')
    if not entry.is_dir():
        try:
            entry.unlink()
        except OSError as e:
            raise DeleteRefused(plain_error(e)) from e
        return None
    hidden = root / f'{HIDDEN_PREFIX}{entry.name}-{datetime.now():%Y%m%d%H%M%S%f}'
    try:
        entry.rename(hidden)
    except OSError as e:
        raise DeleteRefused(plain_error(e)) from e
    try:
        shutil.rmtree(hidden)                                     # 文件夹里的替身只删替身本身，不顺着删到库外面
    except OSError as e:
        return f'有文件删不掉：{plain_error(e)}。剩下的文件在库里的隐藏文件夹「{hidden.name}」，可以在访达里手动删掉'
    return None


def record(log: Path, library: str, what: str, name: str) -> None:
    line = '｜'.join(' '.join(str(x).split()) for x in (f'{datetime.now():%Y-%m-%d %H:%M:%S}', library, what, name))
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open('a', encoding='utf-8') as f:
        f.write(line + '\n')                                      # 歌名里有换行也只占一行
