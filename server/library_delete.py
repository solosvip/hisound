"""从库里物理删除（工单-004）。维护者定的真删除：不留副本、不进废纸篓；删之前由界面先让用户确认。

两个入口，都不认「音乐」还是「音效」，以后音效库直接用：
  remove_entry(库目录, 要删的东西)  只删库目录下面紧挨着的一层（一首歌的文件夹，或者库里的一个文件）；
                                     别的路径、替身（符号链接）、库目录本身一律拒绝，抛 DeleteRefused
  record(记录文件, 库名, 删了什么, 名字)  在删除记录里追加一行：什么时候、哪个库、删了什么。只记名字，不存文件
"""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path


class DeleteRefused(Exception):
    """不在允许删的范围里，一个文件都没动。"""


def remove_entry(root: Path, entry: Path) -> None:
    if entry.is_symlink():
        raise DeleteRefused(f'{entry.name} 是替身（符号链接），不删')
    if not entry.exists():
        raise DeleteRefused(f'{entry.name} 已经不在了')
    if entry.resolve().parent != root.resolve():
        raise DeleteRefused(f'{entry} 不在库目录下面紧挨着的一层，不删')
    if entry.is_dir():
        shutil.rmtree(entry)                                      # 文件夹里的替身只删替身本身，不顺着删到库外面
    else:
        entry.unlink()


def record(log: Path, library: str, what: str, name: str) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open('a', encoding='utf-8') as f:
        f.write(f'{datetime.now():%Y-%m-%d %H:%M:%S}｜{library}｜{what}｜{name}\n')
