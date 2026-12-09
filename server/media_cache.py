"""缩略图和波形的缓存：第一次要时现做，存进 hiSound 自己的缓存文件夹，之后直接读。
缓存的文件名是「歌的编号 + 源文件的修改时间」算出来的：源文件一换（换了封面、换了音频），缓存自然作废。

对外都以 MediaCache(缩略图放哪, 波形放哪) 开头：
  thumb(歌, 封面图)  这首显示的缩略图 (文件, 类型)。封面图由服务按封面池、自带封面算好传进来；没有就 (None, None)。
                    第一次用 sips 缩成 JPEG 存起来；缩不了就退回原图
  peaks(歌)         这首的波形：BINS 个 0～100 的整数
  files(歌, 封面图们)  这首在缓存里的文件（删歌时一起删）：波形，和这些封面图各自的缩略图
  forget_thumb(歌, 封面图)  这首不再用这张封面了（换了封面）：删掉它的缩略图，删歌时就不会漏下旧的
  warm(歌们)        后台把这些歌的波形先算好（低优先级、3 个线程），第一次打开列表就不用等
「歌」是服务读曲库得到的一首：要有 id 和 _audio（音频文件）。
"""
from __future__ import annotations

import array
import hashlib
import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

BINS = 120
THUMB_PX = 440                                   # 列表里的封面和详情框的大封面，retina 两倍都还有余量
FFMPEG = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
SIPS = '/usr/bin/sips'


def cache_key(song: dict, src: Path) -> str:
    return hashlib.sha1(f"{song['id']}|{src.stat().st_mtime_ns}".encode()).hexdigest()[:20]


class MediaCache:
    def __init__(self, thumbs: Path, peaks: Path):
        self.thumbs = thumbs
        self.peaks_dir = peaks
        self._locks: dict[str, threading.Lock] = {}               # 同一张缩略图、同一条波形只做一次，别的请求等它做完
        self._guard = threading.Lock()

    def _lock(self, key: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(key, threading.Lock())

    def thumb(self, song: dict, src: Path | None) -> tuple[Path | None, str | None]:
        if not src:
            return None, None
        out = self.thumbs / f'{cache_key(song, src)}.jpg'
        key = out.stem
        if out.is_file():
            return out, 'image/jpeg'
        with self._lock(key):
            if not out.is_file():
                self.thumbs.mkdir(parents=True, exist_ok=True)
                tmp = self.thumbs / f'{key}.tmp.jpg'
                r = subprocess.run([SIPS, '-s', 'format', 'jpeg', '-s', 'formatOptions', '82', '-Z', str(THUMB_PX), str(src), '--out', str(tmp)],
                                   capture_output=True, timeout=30)
                if r.returncode == 0 and tmp.is_file():
                    os.replace(tmp, out)
                else:
                    tmp.unlink(missing_ok=True)
                    return src, 'image/png' if src.suffix.lower() == '.png' else 'image/jpeg'
        return out, 'image/jpeg'

    def peaks(self, song: dict) -> list[int]:
        """解码成 8 kHz 单声道，切成 BINS 段取均方根，再以第 97 百分位为满格归一，存成 0~100 的整数列表。"""
        src = song['_audio']
        out = self.peaks_dir / f'{cache_key(song, src)}.json'
        key = out.stem
        if out.is_file():
            return json.loads(out.read_text(encoding='utf-8'))
        with self._lock('p' + key):
            if out.is_file():
                return json.loads(out.read_text(encoding='utf-8'))
            r = subprocess.run([FFMPEG, '-v', 'error', '-i', str(src), '-ac', '1', '-ar', '8000', '-f', 'f32le', '-'], capture_output=True, timeout=120)
            a = array.array('f')
            a.frombytes(r.stdout[:len(r.stdout) // 4 * 4])
            n = len(a)
            if not n:
                return [0] * BINS
            vals = []
            for i in range(BINS):
                seg = a[i * n // BINS:max(i * n // BINS + 1, (i + 1) * n // BINS)]
                vals.append((sum(x * x for x in seg) / max(1, len(seg))) ** 0.5)
            top = sorted(vals)[int(BINS * 0.97)] or 1e-9
            res = [min(100, round(v / top * 100)) for v in vals]
            self.peaks_dir.mkdir(parents=True, exist_ok=True)
            tmp = self.peaks_dir / f'{key}.tmp'
            tmp.write_text(json.dumps(res), encoding='utf-8')
            os.replace(tmp, out)
            return res

    def files(self, song: dict, covers) -> list[Path]:
        found = []
        for src, folder, suffix in ((song['_audio'], self.peaks_dir, '.json'), *((c, self.thumbs, '.jpg') for c in covers)):
            try:
                if src:
                    found.append(folder / f'{cache_key(song, src)}{suffix}')
            except OSError:
                pass                                              # 源文件已经不在了，算不出缓存名
        return found

    def forget_thumb(self, song: dict, src: Path) -> None:
        try:
            (self.thumbs / f'{cache_key(song, src)}.jpg').unlink(missing_ok=True)
        except OSError:
            pass                                                  # 那张图已经不在了，算不出缓存名

    def warm(self, songs) -> None:
        from concurrent.futures import ThreadPoolExecutor
        try:
            os.nice(10)
        except OSError:
            pass

        def one(song):
            try:
                self.peaks(song)
            except Exception:
                pass                                              # 一首解不出来不挡别的；要看时再报错
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(one, songs))
