"""音效库（工单-021，规格-04、规格-06）：一个文件夹里的音频文件就是音效。不改、不挪里面的文件，也不建这个文件夹；
只有你在页面上确认「永久删除」的音效，才把那个文件真删掉（工单-004：维护者定音乐和音效都能删，不进废纸篓）。

  SfxLibrary(音效库文件夹, 时长记录文件)
  items()       现读文件夹，回 {编号: 音效}；别处正在读就等它读完
  peek(秒)      在后台读一遍，这么多秒内读完就回 {编号: 音效}，没读完回 None（页面先显示进度，工单-028）
  progress()    正在读的进度 {done, total}：要读时长的文件读了几个、一共几个
  get(编号)     这个音效；上次读到的里面没有，就重读一次文件夹（刚放进去的也找得到）。不是音效的编号回 None
  delete(编号)  真删掉这个音效的文件，回删掉的那个音效；删不了抛 DeleteRefused（一个文件都没动）
  move_to(文件夹) 换一个音效库（工单-029），下次读就读那里
  public(音效)  给界面的样子（去掉服务自己用的 _ 开头的）
音效：{ id: 'fx-' 加声音内容的指纹, name: 文件名去掉扩展名, category: 大类, sub: 小类, path: 所在的文件夹（相对音效库）,
        dur: 秒数（读不出来是 0）, added: 放进来的时间, file: 文件名, size: 大小, _audio: 文件 }
编号按内容算（工单-027）：在访达里改名、挪文件夹，编号不变，星标、波形跟着走；内容一样的两个文件，后读到的那个另算一个编号。
大类是第一层文件夹，小类是第二层（更深的也算第二层那一类）；直接放在音效库里的是「未分类」，直接放在大类里的小类是空的。
时长和指纹按相对路径记在时长记录文件里；找不到时再按「大小、修改时间」找（挪过、改过名的文件这两样不变），都没变就不重读。
放进来的时间取文件的修改时间和状态改变时间里晚的那个：在访达里复制进来的文件保留原来的修改时间，状态改变时间是复制进来的那一刻。
隐藏的文件和文件夹、符号链接不算。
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
CHUNK = 64 * 1024                                                   # 指纹取开头、结尾各这么多


def sfx_id(rel: str) -> str:
    """按相对路径算的编号：内容一样的文件撞了编号时，后读到的那个用它。"""
    return PREFIX + hashlib.sha1(rel.encode('utf-8')).hexdigest()[:16]


def fingerprint(f: Path, size: int) -> str:
    """声音内容的指纹：大小加开头、结尾各 64KB。读不了回空字符串。"""
    h = hashlib.sha1(str(size).encode())
    try:
        with open(f, 'rb') as fh:
            h.update(fh.read(CHUNK))
            if size > CHUNK:
                fh.seek(max(CHUNK, size - CHUNK))
                h.update(fh.read(CHUNK))
    except OSError:
        return ''
    return h.hexdigest()[:16]


def public(item: dict) -> dict:
    return {k: v for k, v in item.items() if not k.startswith('_')}


def content_id(f: Path) -> str:
    """按内容算的编号（内容一样的文件撞号时服务另算，见 SfxLibrary）。整理预览拿它去试听。"""
    return PREFIX + fingerprint(f, f.stat().st_size)


def _measure(job: tuple[Path, int, float | None]) -> tuple[float, str]:
    """时长和指纹；known 是记下的时长（旧的记录里没有指纹，只补指纹）。"""
    f, size, known = job
    if known is not None:
        return known, fingerprint(f, size)
    try:
        length = round(duration(f), 3)
    except AudioError:
        length = 0.0
    return length, fingerprint(f, size)


def _where(rel: str) -> tuple[str, str, str]:
    """大类、小类、所在的文件夹。"""
    parts = rel.split('/')[:-1]
    return (parts[0] if parts else UNSORTED), (parts[1] if len(parts) > 1 else ''), '/'.join(parts)


class SfxLibrary:
    def __init__(self, folder: Path, index: Path):
        self.folder, self.index = folder, index
        self._items: dict[str, dict] = {}
        self._lock = threading.Lock()                               # 同一时间只读一遍
        self._state = threading.Lock()                              # 管后台读的那一遍和进度
        self._runner: threading.Thread | None = None
        self._job: dict = {}                                        # 后台那一遍：{'done': 读完了没有, 'items': 读到的}
        self._progress = {'done': 0, 'total': 0}

    def items(self) -> dict[str, dict]:
        with self._lock:
            return self._read()

    def peek(self, wait: float) -> dict[str, dict] | None:
        with self._state:
            if self._runner is None or not self._runner.is_alive():
                self._job = {'done': threading.Event(), 'items': {}}
                self._runner = threading.Thread(target=self._read_in_background, args=(self._job,), daemon=True)
                self._runner.start()
            job = self._job
        return job['items'] if job['done'].wait(wait) else None

    def progress(self) -> dict:
        with self._state:
            return dict(self._progress)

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

    def move_to(self, folder: Path) -> None:
        with self._lock:
            self.folder = folder
            self._items = {}
        with self._state:
            self._runner = None                                     # 还在收尾的那一遍读的是旧的：下次 peek 重新读

    # ---------- 内部 ----------
    def _read_in_background(self, job: dict) -> None:
        try:
            job['items'] = self.items()
        finally:
            job['done'].set()

    def _read(self) -> dict[str, dict]:
        found = self._walk()
        saved = self._load()
        by_stat = {tuple(v[:2]): v for v in saved.values() if isinstance(v, list) and len(v) == 4}
        index, stale = {}, []
        for f, rel, st in found:
            old = saved.get(rel)
            if not (isinstance(old, list) and len(old) == 4 and old[:2] == [st.st_size, st.st_mtime_ns]):
                old = by_stat.get((st.st_size, st.st_mtime_ns))     # 挪过、改过名的：大小和修改时间都没变
            if old:
                index[rel] = old
            else:
                was = saved.get(rel)                                # 旧的记录只有时长没有指纹：时长照用
                known = was[2] if isinstance(was, list) and len(was) == 3 and was[:2] == [st.st_size, st.st_mtime_ns] else None
                stale.append((f, rel, st, known))
        with self._state:
            self._progress = {'done': 0, 'total': len(stale)}
        if stale:
            with ThreadPoolExecutor(WORKERS) as pool:
                for (f, rel, st, _), (length, fp) in zip(stale, pool.map(_measure, [(s[0], s[2].st_size, s[3]) for s in stale])):
                    index[rel] = [st.st_size, st.st_mtime_ns, length, fp]
                    with self._state:
                        self._progress['done'] += 1
        if index != saved:
            self._save(index)
        self._items = {}
        for f, rel, st in found:
            item_id = PREFIX + index[rel][3] if index[rel][3] else sfx_id(rel)
            if item_id in self._items:
                item_id = sfx_id(rel)                               # 内容一样的另一个文件
            big, sub, path = _where(rel)
            self._items[item_id] = {'id': item_id, 'name': f.stem, 'category': big, 'sub': sub, 'path': path, 'dur': index[rel][2],
                                    'added': max(st.st_mtime, st.st_ctime), 'file': f.name, 'size': st.st_size, '_audio': f}
        return dict(self._items)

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
