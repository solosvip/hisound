"""音效库（工单-021，规格-04）：一个文件夹里的音频文件就是音效。不改、不挪里面的文件，也不建这个文件夹；
只有你在页面上确认「永久删除」的音效，才把那个文件真删掉（工单-004：维护者定音乐和音效都能删，不进废纸篓）。

  SfxLibrary(音效库文件夹, 时长记录文件)
  items()       现读文件夹，回 {编号: 音效}。时长按「相对路径、大小、修改时间」记在时长记录文件里，没变就不重读
  get(编号)     这个音效；上次读到的里面没有，就重读一次文件夹（刚放进去的也找得到）。不是音效的编号回 None
  delete(编号)  真删掉这个音效的文件，回删掉的那个音效；删不了抛 DeleteRefused（一个文件都没动）
  public(音效)  给界面的样子（去掉服务自己用的 _ 开头的）
音效：{ id: 'fx-' 加相对路径算出的 16 位, name: 文件名去掉扩展名, category: 分类, dur: 秒数（读不出来是 0）,
        added: 放进来的时间, file: 文件名, size: 大小, _audio: 文件 }
放进来的时间取文件的修改时间和状态改变时间里晚的那个：在访达里复制进来的文件保留原来的修改时间，状态改变时间是复制进来的那一刻。
分类是它所在的第一层子文件夹的名字（更深的也算这一类）；直接放在音效库里的是「未分类」。隐藏的文件和文件夹、符号链接不算。
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from audio_info import AudioError, duration, is_audio
from library_delete import DeleteRefused, remove_entry

PREFIX = 'fx-'                                                      # 音效的编号都以它开头，和歌的编号（文件夹名）分开
UNSORTED = '未分类'
WORKERS = 8                                                         # 第一次读时长时同时读几个


def sfx_id(rel: str) -> str:
    return PREFIX + hashlib.sha1(rel.encode('utf-8')).hexdigest()[:16]


def public(item: dict) -> dict:
    return {k: v for k, v in item.items() if not k.startswith('_')}


def _length(f: Path) -> float:
    try:
        return round(duration(f), 3)
    except AudioError:
        return 0.0


class SfxLibrary:
    def __init__(self, folder: Path, index: Path):
        self.folder, self.index = folder, index
        self._items: dict[str, dict] = {}
        self._lock = threading.Lock()

    def items(self) -> dict[str, dict]:
        with self._lock:
            found = self._walk()
            saved = self._load()
            index, stale = {}, []
            for f, rel, st in found:
                old = saved.get(rel)
                if isinstance(old, list) and len(old) == 3 and old[:2] == [st.st_size, st.st_mtime_ns]:
                    index[rel] = old
                else:
                    stale.append((f, rel, st))
            if stale:
                with ThreadPoolExecutor(WORKERS) as pool:
                    for (f, rel, st), dur in zip(stale, pool.map(_length, [s[0] for s in stale])):
                        index[rel] = [st.st_size, st.st_mtime_ns, dur]
            if index != saved:
                self._save(index)
            self._items = {}
            for f, rel, st in found:
                item_id = sfx_id(rel)
                self._items[item_id] = {'id': item_id, 'name': f.stem, 'category': rel.split('/')[0] if '/' in rel else UNSORTED,
                                        'dur': index[rel][2], 'added': max(st.st_mtime, st.st_ctime), 'file': f.name, 'size': st.st_size, '_audio': f}
            return dict(self._items)

    def get(self, item_id: str) -> dict | None:
        if not str(item_id).startswith(PREFIX):
            return None
        with self._lock:
            item = self._items.get(item_id)
        if item and item['_audio'].is_file():
            return item
        return self.items().get(item_id)

    def delete(self, item_id: str) -> dict:
        item = self.get(item_id)
        if not item:
            raise DeleteRefused('音效库里已经没有这个音效了')
        f = item['_audio']
        if not f.resolve().is_relative_to(self.folder.resolve()):
            raise DeleteRefused(f'「{f.name}」不在音效库里，不删')
        remove_entry(f.parent, f)                                   # 不是替身、确实在那一层才删
        with self._lock:
            self._items.pop(item_id, None)
        return item

    # ---------- 内部 ----------
    def _walk(self) -> list[tuple[Path, str, os.stat_result]]:
        found = []
        if not self.folder.is_dir():
            return found
        for root, dirs, files in os.walk(self.folder):
            dirs[:] = sorted(d for d in dirs if not d.startswith('.') and not (Path(root) / d).is_symlink())
            for name in sorted(files):
                f = Path(root) / name
                if name.startswith('.') or f.is_symlink() or not is_audio(f):
                    continue
                try:
                    found.append((f, f.relative_to(self.folder).as_posix(), f.stat()))
                except OSError:
                    continue                                        # 读的途中被挪走了
        return found

    def _load(self) -> dict:
        try:
            data = json.loads(self.index.read_text(encoding='utf-8'))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self, index: dict) -> None:
        try:
            self.index.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.index.with_suffix('.tmp')
            tmp.write_text(json.dumps(index, ensure_ascii=False), encoding='utf-8')
            os.replace(tmp, self.index)
        except OSError:
            pass                                                    # 记不下来只是下次再读一遍时长
