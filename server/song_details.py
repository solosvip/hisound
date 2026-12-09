"""歌曲详情（工单-017）：改一首歌的歌名、歌手、专辑，改之前先把旧的详情另存一份，能一键恢复成 hiSound 第一次改它之前的样子。
这是 hiSound 会写曲库的两处之一（另一处是删歌，见 library_delete.py），维护者 2026-12-09 同意做。

对外都以 SongDetails(备份放哪) 开头：
  edit(歌的文件夹, {'title': 歌名, 'artist': 歌手, 'album': 专辑})  改给了的这几项，回改好后的详情（dict）。
      只写真变了的项（文件里本来没有、又填了空的，不算变）；一项都没变就什么也不写。
      输入不对、文件读不出来或写不进去，抛 DetailsRefused，曲库里一个文件都没动。
  restore(歌的文件夹)  写回最早那份备份（hiSound 第一次改它之前的样子），回写回后的详情。写回之前同样先备份现在这份。
  edited(歌的文件夹)  现在的详情和最早那份备份不一样（改过、还没恢复）
备份认的是歌，不只是文件夹名：备份里的音频（音频SHA256、音频文件）和现在的不一样，就是别的歌留下的
（同名的文件夹在访达里删了、后来又加回来一首），不能拿来恢复，下次改时清掉重记。
  forget(歌的编号)  删掉这首的全部备份（删歌时用：真删除不留副本）

「歌曲详情.json」照维护者自己的识别脚本的写法写：其余字段和顺序不动，两格缩进、中文不转义、末尾换行；
先写临时文件再整体换上，写到一半断电不会留下半个文件。备份是改之前那个文件的原样拷贝，放在 备份处/<歌的编号>/<时间>.json。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import threading
from datetime import datetime
from pathlib import Path

from library_delete import plain_error

INFO = '歌曲详情.json'
FIELDS = {'title': '歌名', 'artist': '歌手', 'album': '专辑'}     # 界面上的名字 → 详情文件里的字段
MAX_CHARS = 200
IDENTITY = ('音频SHA256', '音频文件')                            # 认是不是同一首歌
CONTROL = re.compile(r'[\x00-\x1f\x7f]')


class DetailsRefused(Exception):
    """没改：输入不对，或者详情文件读不出来、写不进去。曲库里一个文件都没动。"""


def clean(field: str, value) -> str:
    """一项输入 → 要写进去的字：去掉首尾空白；歌名不能空；不超过 200 字；不许换行这类控制字符。"""
    name = FIELDS[field]
    if not isinstance(value, str):
        raise DetailsRefused(f'{name}要是文字')
    text = value.strip()
    if field == 'title' and not text:
        raise DetailsRefused('歌名不能空着')
    if len(text) > MAX_CHARS:
        raise DetailsRefused(f'{name}太长了，最多 {MAX_CHARS} 个字')
    if CONTROL.search(text):
        raise DetailsRefused(f'{name}里不能有换行、制表这类看不见的字符')
    return text


class SongDetails:
    def __init__(self, backups: Path):
        self.backups = backups
        self._lock = threading.Lock()

    def edit(self, folder: Path, changes: dict) -> dict:
        wanted = {FIELDS[k]: clean(k, v) for k, v in changes.items() if k in FIELDS}
        with self._lock:
            info, raw, data = self._read(folder)
            changed = {k: v for k, v in wanted.items() if str(data.get(k) or '') != v}
            if not changed:
                return data
            if self._original(folder.name, data) is None:
                self.forget(folder.name)                          # 没有备份，或者是别的歌留下的：从这次起重新记
            self._backup(folder.name, raw)
            data.update(changed)
            self._write(info, (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
            return data

    def restore(self, folder: Path) -> dict:
        with self._lock:
            info, raw, data = self._read(folder)
            original = self._original(folder.name, data)
            if original is None:
                raise DetailsRefused('hiSound 没改过这首的详情，没有可恢复的')
            if original != raw:
                self._backup(folder.name, raw)
                self._write(info, original)
            return json.loads(original.decode('utf-8'))

    def edited(self, folder: Path) -> bool:
        try:
            _, raw, data = self._read(folder)
            original = self._original(folder.name, data)
        except DetailsRefused:
            return False
        return original is not None and original != raw

    def forget(self, song_id: str) -> None:
        shutil.rmtree(self._dir(song_id), ignore_errors=True)

    def _dir(self, song_id: str) -> Path:
        return self.backups / song_id

    def _original(self, song_id: str, current: dict) -> bytes | None:
        """最早那份备份（hiSound 第一次改这首之前的样子）；没有备份，或者备份是别的歌留下的，回 None。读不出来抛 DetailsRefused。"""
        found = sorted(self._dir(song_id).glob('*.json'))
        if not found:
            return None
        try:
            raw = found[0].read_bytes()
        except OSError as e:
            raise DetailsRefused(f'备份读不出来：{plain_error(e)}') from e
        try:
            old = json.loads(raw.decode('utf-8'))
        except ValueError:
            return None
        same = isinstance(old, dict) and all(old.get(k) == current.get(k) for k in IDENTITY)
        return raw if same else None

    def _read(self, folder: Path) -> tuple[Path, bytes, dict]:
        info = folder / INFO
        if info.is_symlink():
            raise DetailsRefused('详情文件是替身（符号链接），不改')
        try:
            raw = info.read_bytes()
            data = json.loads(raw.decode('utf-8'))
        except FileNotFoundError:
            raise DetailsRefused('这首的详情文件已经不在了') from None
        except OSError as e:
            raise DetailsRefused(f'详情文件读不出来：{plain_error(e)}') from e
        except ValueError:
            raise DetailsRefused('详情文件格式坏了（不是有效的 JSON），先在访达里修好它') from None
        if not isinstance(data, dict):
            raise DetailsRefused('详情文件格式不对（要是一个 JSON 对象）')
        return info, raw, data

    def _backup(self, song_id: str, raw: bytes) -> None:
        folder = self._dir(song_id)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f'{datetime.now():%Y%m%d-%H%M%S-%f}.json').write_bytes(raw)
        except OSError as e:
            raise DetailsRefused(f'改之前存不了备份，没改：{plain_error(e)}') from e

    def _write(self, info: Path, content: bytes) -> None:
        """整体换上新的详情文件。歌的文件夹的修改时间照旧：详情里没写识别时间的歌拿它当入库时间，改个名不该变成「最近添加」。"""
        folder = info.parent
        tmp = info.with_name(f'.{INFO}.hisound-tmp')
        try:
            before = folder.stat()
            tmp.write_bytes(content)
            os.replace(tmp, info)
        except OSError as e:
            tmp.unlink(missing_ok=True)
            raise DetailsRefused(f'写不进去，没改：{plain_error(e)}') from e
        try:
            os.utime(folder, ns=(before.st_atime_ns, before.st_mtime_ns))
        except OSError:
            pass                                                  # 改好了，只是入库时间可能变成现在
