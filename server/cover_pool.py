"""封面池（工单-003）：hiSound 里每首歌显示的封面，从使用者指定的一个图片文件夹里随机分一张，分了就不再变。

对外的入口都以 CoverPool(图片文件夹, 存放处) 开头：
  cover_for(歌的编号)  这首歌显示的图（存放处里副本的路径）；第一次问时现分一张。给不出就是 None，由调用方退回歌曲自带的封面。
                       加 assign=False 只看分好的那张、不现分（删歌时找缓存用）
  can_cover(歌的编号)  给不给得出图（不现分）：列表接口用它告诉界面这首有没有封面
  key(歌的编号)        这首现在用的是哪张图（指纹，没有就是空的）：界面拿它判断封面换没换
  warm(歌的编号们)     先把这些歌都分好（服务启动后在后台跑）
  release(歌的编号)    这首歌被删了：分给它的图放回池里，留给新歌；没有别的歌用这张时，副本也删掉
换封面（工单-018，详情框里先预览、点保存才换）：
  candidate(歌的编号, 看过的)  「换一张」：从池里挑一张这首现在没用、这次也没看过的（都看过了就只避开现在的和刚看的那张），
                       存好副本，回指纹；池里没有别的图回 None
  adopt(图片的内容)    「选图片…」和拖图：把使用者自己的一张图（浏览器原样传来的字节）存成副本，回指纹；打不开（不是图片）回 None
  choose(歌的编号, 指纹)  点保存：这首换成这张，记成「自己选的」。自己选的不管封面池开没开都显示
  image(指纹)          这张图的副本（详情框里预览用）；没有就 None
  prune()              删掉哪首歌都没在用的副本（预览过没选的；服务启动时清）
没设文件夹时 cover_for、can_cover 只给自己选过的，warm、candidate 什么也不做；release 照样清记录（设置去掉以后删的歌，也不该占着图）。
曲库里的文件一律不碰。

存放处（hiSound 用 data/cover-pool/）里有两样东西：
  assigned.json  歌的编号 → 图的指纹、分配时图在文件夹里的位置（只给人看）、分配时间；自己选的另有 chosen: true
  <指纹>.jpg     分到的图的副本：JPEG，最长边超过 1024 才缩小。池里的原图以后挪走、改名、删掉，这首歌的封面都不变
认图靠指纹（文件大小 + 开头和结尾各 64 KB 的摘要），不靠文件名：换了子文件夹、改了名的图仍算同一张，不会再分给别的歌；
内容完全一样的两个文件也只算一张。设置换成另一个文件夹时，已分好的歌不变，只有新歌从新文件夹里分。
怎么抽：先从还没分出去的图里随机抽；全分完了，从用得最少的里抽。打不开的图（坏图、不是图片）跳过换一张。
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

IMAGE_SUFFIXES = {'.png', '.jpg', '.jpeg', '.webp', '.heic', '.gif', '.tif', '.tiff', '.bmp', '.avif'}
MAX_SIDE = 1024                    # 副本最长边：列表里的封面、比较区和详情里的大图都够用
SIPS = '/usr/bin/sips'             # macOS 自带的图片工具
EDGE = 64 * 1024                   # 指纹读开头、结尾各这么多字节
LISTING_SECONDS = 10               # 池里有哪些图，扫一次管这么久：启动后连着分几百首时不用每首都把文件夹从头扫一遍


def fingerprint(path: Path) -> str:
    """一张图的指纹：文件大小 + 开头和结尾各 64 KB 的摘要。不用读完整张图，改名、挪位置都不变。"""
    size = path.stat().st_size
    h = hashlib.sha1(str(size).encode())
    with path.open('rb') as f:
        h.update(f.read(EDGE))
        if size > EDGE:
            f.seek(max(EDGE, size - EDGE))
            h.update(f.read())
    return h.hexdigest()[:20]


def save_copy(src: Path, dest: Path) -> bool:
    """把池里的一张图存成副本 dest（JPEG）。sips 的 -Z 会把小图放大，所以先量尺寸，超过 MAX_SIDE 才缩。打不开就返回 False。"""
    try:
        r = subprocess.run([SIPS, '-g', 'pixelWidth', '-g', 'pixelHeight', str(src)], capture_output=True, text=True, timeout=30)
        sides = [int(n) for n in re.findall(r'pixel(?:Width|Height): (\d+)', r.stdout)]
        if r.returncode != 0 or len(sides) != 2:
            return False                                          # 坏图、不是图片：sips 量出来是 <nil>
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.stem + '.tmp.jpg')
        shrink = ['-Z', str(MAX_SIDE)] if max(sides) > MAX_SIDE else []
        r = subprocess.run([SIPS, '-s', 'format', 'jpeg', '-s', 'formatOptions', '90', *shrink, str(src), '--out', str(tmp)],
                           capture_output=True, timeout=60)
        if r.returncode == 0 and tmp.is_file() and tmp.stat().st_size:
            os.replace(tmp, dest)                                 # 写完再换上，中途断电不会留下半张图
            return True
        tmp.unlink(missing_ok=True)
        return False
    except (OSError, subprocess.SubprocessError, ValueError):
        return False


class CoverPool:
    def __init__(self, folder: Path | str | None, store: Path, rng: random.Random | None = None):
        self.folder = Path(folder).expanduser() if folder else None
        self.store = store
        self._rng = rng or random.SystemRandom()
        self._lock = threading.Lock()                             # 分新图时排队，同一张图不会同时分给两首歌
        self._records: dict | None = None                         # 第一次用时从 assigned.json 读
        self._broken = False                                      # assigned.json 坏了：不分、不写，免得把所有歌重分一遍
        self._prints: dict[tuple, str] = {}                       # (路径, 大小, 修改时间) → 指纹：图没变就不重算
        self._listing: tuple[float, dict[str, Path]] | None = None
        self._bad: set[str] = set()                               # 这次运行里打不开的图

    def cover_for(self, song_id: str, assign: bool = True) -> Path | None:
        if not self.folder:
            return self._chosen(song_id)
        ready = self._ready(song_id)
        if ready:
            return ready                                          # 分好的直接给，不和正在分新图的排队
        if not assign:
            return self._ready(song_id) if self._ensure_loaded() else None
        with self._lock:
            records = self._load()
            if records is None:
                return None
            rec = records.get(song_id)
            if rec:
                copy = self._copy_path(rec['image'])
                if copy.is_file():
                    return copy
                src = self._images().get(rec['image'])              # 副本没了（比如清过 data/）：原图还在池里就照它再存一份
                if src and save_copy(src, copy):
                    return copy
                # 副本和原图都没了：这张图再也拿不回来，只能重新分一张
            return self._assign(song_id)

    def can_cover(self, song_id: str) -> bool:
        if not self._ensure_loaded():
            return False
        if not self.folder:
            return self._chosen(song_id) is not None
        return self._ready(song_id) is not None or bool(self._images())

    def key(self, song_id: str) -> str:
        if not self._ensure_loaded():
            return ''
        rec = self._records.get(song_id)
        return rec['image'] if rec and (self.folder or rec.get('chosen')) else ''

    def candidate(self, song_id: str, seen=()) -> str | None:
        if not self.folder:
            return None
        seen = [str(s) for s in seen]
        with self._lock:
            records = self._load()
            if records is None:
                return None
            current = (records.get(song_id) or {}).get('image')
            return self._pick({current, *seen}) or (self._pick({current, *seen[-1:]}) if seen else None)

    def adopt(self, data: bytes) -> str | None:
        self.store.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.store, prefix='.upload-', suffix='.img') as f:
            f.write(data)
            f.flush()
            fp = fingerprint(Path(f.name))
            with self._lock:
                copy = self._copy_path(fp)
                return fp if copy.is_file() or save_copy(Path(f.name), copy) else None

    def choose(self, song_id: str, fp: str) -> bool:
        with self._lock:                                          # 拿着锁再看副本在不在：同时删歌放回这张图时，不会记下一张没有副本的
            records = self._load()
            if not self.image(fp) or records is None:
                return False                                      # 记录坏了：不写，免得把所有歌重分一遍
            src = self._images().get(fp) if self.folder else None
            records[song_id] = {'image': fp, 'from': src.relative_to(self.folder).as_posix() if src else '自己选的图',
                                'at': datetime.now().isoformat(timespec='seconds'), 'chosen': True}
            self._save()
        return True

    def image(self, fp: str) -> Path | None:
        copy = self._copy_path(fp) if isinstance(fp, str) and re.fullmatch(r'[0-9a-f]{20}', fp) else None
        return copy if copy and copy.is_file() else None

    def prune(self) -> None:
        with self._lock:
            records = self._load()
            if records is None or not self.store.is_dir():
                return
            used = {r['image'] for r in records.values()}
            for f in self.store.glob('*.jpg'):
                if f.name.split('.')[0] not in used:
                    f.unlink(missing_ok=True)

    def warm(self, song_ids) -> None:
        if not self.folder:
            return
        if not self.folder.is_dir():
            print(f'封面池的文件夹找不到：{self.folder}（已分好的封面照常显示，没分的先用歌曲自带的封面）', file=sys.stderr, flush=True)
        for song_id in song_ids:
            try:
                self.cover_for(song_id)
            except Exception as e:                                # 一首出错不挡别的歌
                print(f'封面池：给 {song_id} 分封面时出错：{e}', file=sys.stderr)

    def release(self, song_id: str) -> None:
        with self._lock:
            records = self._load()
            rec = (records or {}).pop(song_id, None)
            if not rec:
                return
            self._save()
            if not any(r['image'] == rec['image'] for r in records.values()):
                self._copy_path(rec['image']).unlink(missing_ok=True)

    def _ensure_loaded(self) -> bool:
        """分配记录读进来了没有：只有第一次读时排队（列表接口一次问几百首，不能每首都等）。记录坏了返回 False。"""
        if self._records is None and not self._broken:
            with self._lock:
                self._load()
        return not self._broken

    def _chosen(self, song_id: str) -> Path | None:
        """自己选过的封面（没开封面池时也显示）。"""
        if not self._ensure_loaded():
            return None
        rec = self._records.get(song_id)
        return self._ready(song_id) if rec and rec.get('chosen') else None

    def _ready(self, song_id: str) -> Path | None:
        """已经分好、副本也在：直接给。只读，不用锁。"""
        rec = (self._records or {}).get(song_id)
        copy = self._copy_path(rec['image']) if rec else None
        return copy if copy and copy.is_file() else None

    def _assign(self, song_id: str) -> Path | None:
        fp = self._pick(set())
        if not fp:
            return None                                           # 池里没有能用的图：退回歌曲自带的封面
        self._records[song_id] = {'image': fp, 'from': self._images()[fp].relative_to(self.folder).as_posix(),
                                  'at': datetime.now().isoformat(timespec='seconds')}
        self._save()
        return self._copy_path(fp)

    def _pick(self, avoid: set) -> str | None:
        """抽一张（要拿着锁调）：先从还没分出去的图里随机抽，全分完了从用得最少的里抽；avoid 里的不抽。副本存好了才算抽到。"""
        images = self._images()
        used = Counter(r['image'] for r in self._records.values())
        while True:
            ok = sorted(fp for fp in images if fp not in self._bad and fp not in avoid)
            if not ok:
                return None
            least = min(used[fp] for fp in ok)
            fp = self._rng.choice([x for x in ok if used[x] == least])
            copy = self._copy_path(fp)
            if copy.is_file() or save_copy(images[fp], copy):
                return fp
            if images[fp].exists():
                self._bad.add(fp)                                 # 图还在但打不开：这次运行里不再抽它
            else:
                self._listing = None                              # 清单过时了（图刚被挪走）：重扫一遍
                images = self._images()

    def _images(self) -> dict[str, Path]:
        """池里现在能用的图：指纹 → 路径。隐藏文件和不是图片扩展名的文件（如 desktop.ini）不算。"""
        if self._listing and time.monotonic() - self._listing[0] < LISTING_SECONDS:
            return self._listing[1]
        found: dict[str, Path] = {}
        if self.folder and self.folder.is_dir():
            for p in sorted(self.folder.rglob('*')):
                rel = p.relative_to(self.folder)
                if any(part.startswith('.') for part in rel.parts) or p.suffix.lower() not in IMAGE_SUFFIXES or not p.is_file():
                    continue
                try:
                    st = p.stat()
                    key = (str(p), st.st_size, st.st_mtime_ns)
                    if key not in self._prints:
                        self._prints[key] = fingerprint(p)
                except OSError:
                    continue
                found.setdefault(self._prints[key], p)
        self._listing = (time.monotonic(), found)
        return found

    def _copy_path(self, fp: str) -> Path:
        return self.store / f'{fp}.jpg'

    def _load(self) -> dict | None:
        """读分配记录（要拿着锁调）。读不出来就停用封面池，并且不覆盖这个文件。"""
        if self._records is not None or self._broken:
            return self._records
        f = self.store / 'assigned.json'
        try:
            data = json.loads(f.read_text(encoding='utf-8'))
        except FileNotFoundError:
            self._records = {}
            return self._records
        except (OSError, ValueError):
            data = None
        songs = data.get('songs') if isinstance(data, dict) else None
        if not isinstance(songs, dict):
            self._broken = True
            print(f'封面池：{f} 读不出来，先显示歌曲自带的封面；这个文件不会被覆盖，修好或删掉后重启服务', file=sys.stderr)
            return None
        self._records = {str(k): v for k, v in songs.items() if isinstance(v, dict) and isinstance(v.get('image'), str)}
        return self._records

    def _save(self) -> None:
        self.store.mkdir(parents=True, exist_ok=True)
        f = self.store / 'assigned.json'
        tmp = f.with_suffix('.tmp')
        tmp.write_text(json.dumps({'songs': self._records}, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(tmp, f)
