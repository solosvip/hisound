"""认歌（工单-019）：照维护者原来的识别脚本，用 macOS 自带的 shazam 命令取声音指纹（取中间最多 12 秒），
发给 Shazam 的接口（非官方、免费），认出来就带回歌名、歌手、专辑这些和封面。

对外：
  Shazam().recognize(音频文件, 时长秒数)  认出来回一首（dict，见下），没认出来回 None。
      联网、取指纹出错抛 RecognizeError（带一句给人看的原因）；被识别服务拒绝抛 Refused（这时别的歌也不用再试了）。
      两次请求之间至少隔 5 秒；被限速（429）时按它说的等（最多 5 分钟）再试，三次都不行算被拒。
  Shazam().duration(音频文件)  时长秒数（有 ffprobe 用它，没有用 macOS 自带的 afinfo）；读不出来（不是音频、坏了）抛 RecognizeError
  pick()  服务该用哪个：设了环境变量 HISOUND_FAKE_SHAZAM（一个查表文件）就用不联网的假识别，测试用；平常是 Shazam()
认出来的一首：{ title, artist, album, date, label, genre, url, key, cover_url, cover: (图片内容, 扩展名) 或 None, attempt: 识别依据 }
"""
from __future__ import annotations

import base64
import email.utils
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
import zlib
from pathlib import Path

SHAZAM_CLI = '/usr/bin/shazam'
FFPROBE = shutil.which('ffprobe') or '/opt/homebrew/bin/ffprobe'
AFINFO = '/usr/bin/afinfo'                                          # macOS 自带的音频信息工具
HEADERS = {'Content-Type': 'application/json', 'Accept': 'application/json',
           'X-Shazam-Platform': 'IPHONE', 'X-Shazam-AppVersion': '14.1.0', 'User-Agent': 'Shazam/14.1.0'}
MAX_SAMPLE_SECONDS = 12                                            # 本机 shazam 命令取指纹的范围是 3 到 12 秒
MIN_SECONDS = 3
REQUEST_INTERVAL = 5
MAX_WAIT = 300
MAX_COVER = 10 * 1024 * 1024


class RecognizeError(Exception):
    """认这一首时出错（不是「没认出来」）：带一句给人看的原因。"""


class Refused(RecognizeError):
    """识别服务拒绝了请求：别的歌也先别试了。"""


def duration(path: Path) -> float:
    try:
        if Path(FFPROBE).is_file():
            r = subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(path)],
                               capture_output=True, text=True, timeout=30)
            return float(r.stdout.strip())
        r = subprocess.run([AFINFO, str(path)], capture_output=True, text=True, timeout=30)
        return float(re.search(r'estimated duration: ([\d.]+) sec', r.stdout).group(1))
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        raise RecognizeError('读不出这个文件的时长：可能不是音频，或者文件坏了') from None


def check_signature(raw: bytes) -> bytes:
    """shazam 命令写出的文件里取出声音指纹，并核对它的长度和校验码。"""
    start = raw.find(bytes.fromhex('8025feca'))
    sig = raw[start:] if start >= 0 else b''
    if (len(sig) < 48 or len(sig) != struct.unpack_from('<I', sig, 8)[0] + 48
            or zlib.crc32(sig[8:]) != struct.unpack_from('<I', sig, 4)[0]):
        raise RecognizeError('取到的声音指纹不完整')
    return sig


def parse_track(result: dict) -> dict | None:
    """Shazam 回的内容 → 认出来的一首（还没下载封面）；没认出来回 None。"""
    track = result.get('track') if isinstance(result, dict) else None
    if not result.get('matches') or not isinstance(track, dict) or not track.get('key') or not track.get('title'):
        return None
    meta = {}
    for section in track.get('sections') or []:
        if isinstance(section, dict) and section.get('type') == 'SONG':
            meta.update({m.get('title'): m.get('text') for m in section.get('metadata') or [] if isinstance(m, dict)})
    key = str(track['key'])
    url = track.get('url') if str(track.get('url') or '').startswith('https://www.shazam.com/') else f'https://www.shazam.com/track/{key}'
    images = track.get('images') or {}
    return {'title': str(track['title']), 'artist': str(track.get('subtitle') or ''), 'album': str(meta.get('Album') or ''),
            'date': str(meta.get('Released') or ''), 'label': str(meta.get('Label') or ''),
            'genre': str((track.get('genres') or {}).get('primary') or ''), 'url': url, 'key': key,
            'cover_url': images.get('coverarthq') or images.get('coverart') or ''}


def cover_kind(data: bytes) -> str | None:
    """图片内容 → 扩展名；不是认得的图片回 None。"""
    if data.startswith(b'\xff\xd8\xff'):
        return '.jpg'
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return '.png'
    if data.startswith(b'RIFF') and data[8:12] == b'WEBP':
        return '.webp'
    return None


class Shazam:
    def __init__(self, opener=urllib.request.urlopen, sleep=time.sleep, clock=time.monotonic):
        self._open, self._sleep, self._clock = opener, sleep, clock
        self._last = -REQUEST_INTERVAL
        self._lock = threading.Lock()

    duration = staticmethod(duration)

    def recognize(self, path: Path, seconds: float) -> dict | None:
        sample = min(MAX_SAMPLE_SECONDS, seconds)
        offset = round(max(0, (seconds - sample) / 2), 2)
        sig = self._signature(path, offset, sample)
        url = ('https://amp.shazam.com/discovery/v5/en-US/SG/iphone/-/tag/'
               f'{uuid.uuid4()}/{uuid.uuid4()}?sync=true&webv3=true&sampling=true&shazamapiversion=v3')
        payload = {'timezone': 'Asia/Singapore', 'timestamp': int(time.time() * 1000), 'context': {}, 'geolocation': {},
                   'signature': {'uri': 'data:audio/vnd.shazam.sig;base64,' + base64.b64encode(sig).decode(), 'samplems': round(sample * 1000)}}
        track = parse_track(self._request(url, payload))
        attempt = {'起点秒数': offset, '片段秒数': sample}
        if not track:
            return None
        attempt.update({'歌曲编号': track['key'], '歌名': track['title'], '歌手': track['artist']})
        return {**track, 'cover': self._cover(track['cover_url']), 'attempt': attempt}

    def _signature(self, path: Path, offset: float, sample: float) -> bytes:
        with tempfile.TemporaryDirectory(prefix='hisound-sig-') as tmp:
            out = Path(tmp) / 'sig.shazamsignature'
            command = [SHAZAM_CLI, 'signature', '--input', str(path), '--duration', str(sample), '--output', str(out)]
            if offset > 0:
                command += ['--start', str(offset)]
            try:
                subprocess.run(command, check=True, capture_output=True, timeout=60)
                raw = out.read_bytes()
            except (OSError, subprocess.SubprocessError):
                raise RecognizeError('取不到声音指纹（要用 macOS 自带的 shazam 命令）') from None
        return check_signature(raw)

    def _request(self, url: str, payload: dict) -> dict:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=HEADERS)
        for attempt in range(3):
            with self._lock:                                      # 几首一起认时也排队，两次请求至少隔 5 秒
                self._sleep(max(0, REQUEST_INTERVAL - (self._clock() - self._last)))
                self._last = self._clock()
            try:
                with self._open(req, timeout=30) as res:
                    result = json.load(res)
                if not isinstance(result, dict):
                    raise RecognizeError('识别服务回的内容看不懂')
                return result
            except urllib.error.HTTPError as e:
                if e.code in (401, 403) or (e.code == 429 and attempt == 2):
                    raise Refused('识别服务拒绝了请求，过一会儿再试') from None
                if e.code != 429:
                    raise RecognizeError(f'识别服务出错了（{e.code}）') from None
                wait = max(60 * (attempt + 1), retry_after(e.headers.get('Retry-After', '')))
                if wait > MAX_WAIT:
                    raise Refused('识别服务让等太久了，过一会儿再试') from None
                self._sleep(wait)
            except (urllib.error.URLError, OSError, ValueError):
                raise RecognizeError('连不上识别服务（Shazam），检查一下网络') from None
        raise Refused('识别服务拒绝了请求，过一会儿再试')

    def _cover(self, url: str):
        """下载封面；下载不了不算认错，只是这首没有封面。"""
        if not url.startswith('https://'):
            return None
        try:
            with self._open(urllib.request.Request(url, headers={'User-Agent': HEADERS['User-Agent']}), timeout=30) as res:
                data = res.read(MAX_COVER + 1)
        except (urllib.error.URLError, OSError, ValueError):
            return None
        kind = cover_kind(data) if len(data) <= MAX_COVER else None
        return (data, kind) if kind else None


def retry_after(value: str) -> float:
    """限速时服务说的「过多久再来」：秒数或一个时间。看不懂就是 0。"""
    try:
        return float(value)
    except ValueError:
        try:
            return email.utils.parsedate_to_datetime(value).timestamp() - time.time()
        except (TypeError, ValueError):
            return 0


class FakeShazam:
    """测试用，不联网：查表文件是 {音频内容的 SHA256: {title, artist, album, ...}}，查不到就是没认出来；值是 "refuse" 时当成被拒。
    表里每首还可以写 dur（时长秒数，默认 180）、wait（认这首要等几秒，好看到「正在认」）；表外的文件 _wait 秒。"""

    def __init__(self, table: Path):
        self.table = table

    def duration(self, path: Path) -> float:
        found = self._find(path)
        return float(found.get('dur', 180)) if isinstance(found, dict) else 180.0

    def _find(self, path: Path):
        return json.loads(self.table.read_text(encoding='utf-8')).get(hashlib.sha256(path.read_bytes()).hexdigest())

    def recognize(self, path: Path, seconds: float) -> dict | None:
        found = self._find(path)
        wait = found.get('wait') if isinstance(found, dict) else json.loads(self.table.read_text(encoding='utf-8')).get('_wait')
        time.sleep(float(wait or 0))
        if found == 'refuse':
            raise Refused('识别服务拒绝了请求，过一会儿再试')
        if not found:
            return None
        track = {'album': '', 'date': '', 'label': '', 'genre': '', 'url': '', 'key': '0', 'cover_url': '', 'cover': None,
                 **{k: v for k, v in found.items() if k not in ('dur', 'wait')}}
        if isinstance(track['cover'], str):
            track['cover'] = (base64.b64decode(track['cover']), '.png')
        return {**track, 'attempt': {'起点秒数': 0, '片段秒数': min(MAX_SAMPLE_SECONDS, seconds)}}


def pick():
    table = os.environ.get('HISOUND_FAKE_SHAZAM')
    return FakeShazam(Path(table)) if table else Shazam()
