"""添加音乐（工单-019、020，规格-03）：把新歌认好、你确认后加进曲库。原文件一律不动，加进曲库时是复制。

对外都以 Importer(曲库, data 文件夹, 认歌的, 剪映缓存文件夹) 开头，「认歌的」见 server/recognizer.py：
  upload(文件名, 读的流, 长度)  拖进来、选的一个文件：先存进 data/incoming/，排进去认，回这一项
  from_jianying()     剪映缓存里曲库还没有、也不在这一批里的歌（按内容比），排进去认，回新排进去的几项
  jobs()              这一批里的每一项（给界面看的样子，见 public）
  add([{id, title, artist}])  把这几项加进曲库：认出来的用认出的歌名歌手，没认出来的用你填的。回 (加进去的歌的编号, {编号: 没加成的原因})
  clear()             清掉这一批里还没加进曲库的（存下的文件删掉）
  audio(编号)、cover(编号)  试听待添加的那一首、看它的封面
  clean()             服务启动时：删掉上次没加的存档、曲库里上次加到一半的隐藏文件夹
handle(importer, 路径, 请求内容, refresh)  服务收到的写动作（找剪映缓存、加进曲库、清掉），回 (状态码, 回给界面的)；加完调 refresh() 让曲库缓存作废
每一项的状态：waiting 等着认、identifying 在认、found 认出来了、unknown 没认出来、exists 曲库里已经有了、failed 出错、added 加进去了。
认过的结果按音频内容记在 data/import-results.json（封面在 data/import-covers/）：同一个文件再来不再问识别服务。
"""
from __future__ import annotations

import hashlib
import json
import os
import queue
import re
import shutil
import tempfile
import threading
import traceback
import unicodedata
import uuid
from datetime import datetime
from pathlib import Path

from recognizer import MIN_SECONDS, RecognizeError, Refused

AUDIO_SUFFIXES = {'.mp3', '.m4a', '.aac', '.wav', '.flac', '.ogg', '.opus', '.aiff', '.aif'}
MAX_UPLOAD = 1024 ** 3
MAX_CHARS = 200
INFO = '歌曲详情.json'
STAGING = '.正在添加-'                                              # 曲库里放到一半的隐藏文件夹（列曲库时不算歌）
HOW_SHAZAM = 'Shazam 声音指纹（在 hiSound 里添加）'
HOW_MANUAL = '你在 hiSound 里听过这首并填写：歌名、歌手以你填的为准'
CHUNK = 1024 * 1024


class ImportRefused(Exception):
    """这件事做不了：带一句给人看的原因。"""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(CHUNK), b''):
            h.update(block)
    return h.hexdigest()


def safe_name(value: str) -> str:
    """能当文件夹名、文件名的样子（和原来的识别脚本一样）。"""
    value = re.sub(r'[\x00-\x1f/\\:*?"<>|]', ' ', unicodedata.normalize('NFC', value)).strip(' .')
    return value.encode('utf-8')[:160].decode('utf-8', errors='ignore').strip(' .') or '未命名歌曲'


def clean_text(value, what: str, required: bool = False) -> str:
    if not isinstance(value, str):
        value = ''
    value = ' '.join(value.split())
    if required and not value:
        raise ImportRefused(f'{what}不能空着')
    if len(value) > MAX_CHARS:
        raise ImportRefused(f'{what}太长了（最多 {MAX_CHARS} 个字）')
    return value


def public(job: dict) -> dict:
    """给界面看的一项：不带服务自己用的（_ 开头的）。"""
    return {k: v for k, v in job.items() if not k.startswith('_')}


class Importer:
    def __init__(self, lib: Path, data: Path, recognizer, jianying: Path | None = None):
        self.lib, self.recognizer, self.jianying = lib, recognizer, jianying
        self.incoming = data / 'incoming'
        self.results_file = data / 'import-results.json'
        self.covers = data / 'import-covers'
        self._jobs: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._queue: queue.Queue = queue.Queue()
        self._worker: threading.Thread | None = None
        self._hashes: dict[tuple, str] = {}                       # (路径, 大小, 修改时间) → 内容的 SHA256：没变就不重算

    # ---------- 排进去 ----------
    def upload(self, name: str, stream, length: int) -> dict:
        name = safe_name(os.path.basename(str(name)))
        if Path(name).suffix.lower() not in AUDIO_SUFFIXES:
            raise ImportRefused(f'「{name}」不是音频文件（认得 {"、".join(sorted(s[1:] for s in AUDIO_SUFFIXES))}）')
        if not 0 < length <= MAX_UPLOAD:
            raise ImportRefused('文件太大了，最多 1 GB' if length > 0 else '没收到文件')
        job_id = uuid.uuid4().hex[:12]
        folder = self.incoming / job_id
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / name
        try:
            with path.open('wb') as f:
                left = length
                while left > 0:
                    chunk = stream.read(min(CHUNK, left))
                    if not chunk:
                        raise ImportRefused('文件没传完')
                    f.write(chunk)
                    left -= len(chunk)
        except (OSError, ImportRefused):
            shutil.rmtree(folder, ignore_errors=True)
            raise
        return self._enqueue(job_id, name, path, origin='', staged=True)

    def from_jianying(self) -> list[dict]:
        folder = self.jianying
        if not folder or not folder.is_dir():
            raise ImportRefused(f'找不到剪映的缓存文件夹（{folder}）。剪映装在别处的话，在 data/settings.json 里写 "jianyingMusic"。')
        have = set(self._library())
        with self._lock:
            have |= {j['_sha'] for j in self._jobs.values() if j.get('_sha')}
        found = []
        for path in sorted(folder.iterdir()):
            if path.is_symlink() or not path.is_file() or path.suffix.lower() not in AUDIO_SUFFIXES:
                continue
            try:
                sha = self._sha(path)
            except OSError:
                continue                                          # 剪映正在写它：下次再说
            if sha in have:
                continue
            have.add(sha)
            found.append(self._enqueue(uuid.uuid4().hex[:12], path.name, path, origin=str(path), staged=False, sha=sha))
        return found

    def _enqueue(self, job_id, name, path, origin, staged, sha=None) -> dict:
        job = {'id': job_id, 'name': name, 'state': 'waiting', 'title': '', 'artist': '', 'album': '', 'hasCover': False,
               'error': '', 'song': '', '_path': path, '_origin': origin, '_staged': staged, '_sha': sha, '_track': None, '_dur': 0.0, '_cover': None}
        with self._lock:
            self._jobs[job_id] = job
            shown = public(job)                                   # 排进去之前抄一份：排进去以后后台可能马上改它
            if not self._worker or not self._worker.is_alive():
                self._worker = threading.Thread(target=self._work, daemon=True)
                self._worker.start()
        self._queue.put(job_id)
        return shown

    # ---------- 认 ----------
    def _work(self):
        while True:
            job_id = self._queue.get()
            with self._lock:
                job = self._jobs.get(job_id)
                if not job or job['state'] != 'waiting':
                    continue
                job['state'] = 'identifying'
            try:
                self._identify(job)
            except Refused as e:
                self._fail_waiting(str(e))
                self._set(job, state='failed', error=str(e))
            except (RecognizeError, ImportRefused) as e:
                self._set(job, state='failed', error=str(e))
            except Exception:
                traceback.print_exc()
                self._set(job, state='failed', error='认这一首时出错了，详情见服务日志')

    def _identify(self, job):
        path = job['_path']
        try:
            sha = job['_sha'] or self._sha(path)
        except OSError:
            raise ImportRefused('文件读不出来了（被挪走或删了？）') from None
        job['_sha'] = sha
        song = self._library().get(sha)
        if song:
            return self._set(job, state='exists', song=song)
        with self._lock:
            twin = next((j for j in self._jobs.values()
                         if j is not job and j.get('_sha') == sha and j['state'] in ('identifying', 'found', 'unknown')), None)
        if twin:
            return self._set(job, state='exists', error=f'和「{twin["title"] or twin["name"]}」是同一首')
        memo = self._results().get(sha)
        if memo is None:
            memo = self._recognize(path, sha)
        cover = self.covers / memo['cover'] if memo.get('cover') else None
        track = memo.get('track')
        self._set(job, _dur=memo['dur'], _track=track, _cover=cover if cover and cover.is_file() else None)
        if not track:
            return self._set(job, state='unknown', error=memo.get('note', ''))
        self._set(job, state='found', title=track['title'], artist=track['artist'], album=track['album'], hasCover=bool(job['_cover']))

    def _recognize(self, path: Path, sha: str) -> dict:
        seconds = self.recognizer.duration(path)
        memo = {'dur': seconds, 'track': None, 'cover': ''}
        if seconds < MIN_SECONDS:
            memo['note'] = f'只有 {seconds:.1f} 秒，太短了认不出来'
        else:
            track = self.recognizer.recognize(path, seconds)
            if track:
                cover = track.pop('cover', None)
                memo['track'] = track
                if cover:
                    self.covers.mkdir(parents=True, exist_ok=True)
                    (self.covers / f'{sha}{cover[1]}').write_bytes(cover[0])
                    memo['cover'] = f'{sha}{cover[1]}'
        with self._lock:
            results = self._results()
            results[sha] = memo
            self.results_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.results_file.with_suffix('.tmp')
            tmp.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
            os.replace(tmp, self.results_file)
        return memo

    def _fail_waiting(self, why):
        with self._lock:
            for j in self._jobs.values():
                if j['state'] == 'waiting':
                    j.update(state='failed', error=why)

    def _set(self, job, **changes):
        with self._lock:
            job.update(changes)

    # ---------- 加进曲库 ----------
    def add(self, picks) -> tuple[list[str], dict[str, str]]:
        added, notes = [], {}
        for pick in picks if isinstance(picks, list) else []:
            job_id = str(pick.get('id')) if isinstance(pick, dict) else ''
            with self._lock:
                job = self._jobs.get(job_id)
            if not job or job['state'] not in ('found', 'unknown'):
                notes[job_id] = '这一首不在待添加里了'
                continue
            try:
                if job['state'] == 'found':
                    title, artist = job['title'], job['artist']
                else:
                    title = clean_text(pick.get('title'), '歌名', required=True)
                    artist = clean_text(pick.get('artist'), '歌手')
                folder = self._archive(job, title, artist)
            except ImportRefused as e:
                notes[job_id] = str(e)
                continue
            self._set(job, state='added', song=folder.name, title=title, artist=artist)
            if job['_staged']:
                shutil.rmtree(job['_path'].parent, ignore_errors=True)
            added.append(folder.name)
        return added, notes

    def _archive(self, job, title: str, artist: str) -> Path:
        """照原来的识别脚本归档：先在曲库里的隐藏文件夹里放好、核对，再一次改名成正式的文件夹。"""
        src, track = job['_path'], job['_track'] or {}
        try:
            sha = self._sha(src)
        except OSError:
            raise ImportRefused('原文件不在了（被挪走或删了？）') from None
        if sha != job['_sha']:
            raise ImportRefused('原文件在这期间变了，重新加一次试试')
        if sha in self._library():
            raise ImportRefused('曲库里已经有这一首了')
        with src.open('rb') as f:
            header = f.read(12)
        ext = '.m4a' if header[4:8] == b'ftyp' else (src.suffix.lower() or '.mp3')
        name = safe_name(title)
        audio_name = name + ext
        info = {'歌名': title, '歌手': artist, '专辑': track.get('album', ''), '发行日期': track.get('date', ''),
                '唱片公司': track.get('label', ''), '音乐类型': track.get('genre', ''), '歌曲详情页': track.get('url', ''),
                '封面来源': track.get('cover_url', ''), **({'Shazam歌曲编号': track['key']} if track else {}),
                '音频时长秒数': round(job['_dur'], 3), '原文件路径': job['_origin'], '原文件名': job['name'],
                '识别时间': datetime.now().astimezone().isoformat(timespec='seconds'),
                '识别依据': [track['attempt']] if track.get('attempt') else [], '识别方式': HOW_SHAZAM if track else HOW_MANUAL,
                '音频文件': audio_name, '封面文件': '', '音频SHA256': sha}
        try:
            with tempfile.TemporaryDirectory(prefix=STAGING, dir=self.lib) as tmp:
                staging = Path(tmp) / 'song'
                staging.mkdir()
                shutil.copy2(src, staging / audio_name)
                if self._sha(staging / audio_name) != sha:
                    raise ImportRefused('复制进曲库后核对不上，没加；原文件还在')
                cover = job.get('_cover')
                if cover and cover.is_file():
                    info['封面文件'] = '封面' + cover.suffix
                    shutil.copyfile(cover, staging / info['封面文件'])
                (staging / INFO).write_text(json.dumps(info, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
                final = self._free_folder(name, artist, Path(job['name']).stem)
                staging.rename(final)
        except OSError as e:
            raise ImportRefused(f'写不进曲库，没加：{e.strerror or e}') from None
        return final

    def _free_folder(self, title: str, artist: str, stem: str) -> Path:
        for candidate in (title, safe_name(f'{title} - {artist}') if artist else None, safe_name(f'{title} - {stem[:16]}')):
            if candidate and not (self.lib / candidate).exists():
                return self.lib / candidate
        n = 2
        while (self.lib / f'{title} ({n})').exists():
            n += 1
        return self.lib / f'{title} ({n})'

    # ---------- 看、清 ----------
    def jobs(self) -> list[dict]:
        with self._lock:
            return [public(j) for j in self._jobs.values()]

    def clear(self) -> None:
        with self._lock:
            gone = [j for j in self._jobs.values() if j['state'] != 'identifying']
            for j in gone:
                del self._jobs[j['id']]
        for j in gone:
            if j['_staged'] and j['state'] != 'added':
                shutil.rmtree(j['_path'].parent, ignore_errors=True)

    def audio(self, job_id: str) -> Path | None:
        with self._lock:
            job = self._jobs.get(job_id)
        return job['_path'] if job and job['state'] != 'added' and job['_path'].is_file() else None

    def cover(self, job_id: str) -> Path | None:
        with self._lock:
            job = self._jobs.get(job_id)
        return job.get('_cover') if job else None

    def clean(self) -> None:
        shutil.rmtree(self.incoming, ignore_errors=True)
        if self.lib.is_dir():
            for d in self.lib.iterdir():
                if d.name.startswith(STAGING) and d.is_dir() and not d.is_symlink():
                    shutil.rmtree(d, ignore_errors=True)

    # ---------- 内部 ----------
    def _sha(self, path: Path) -> str:
        st = path.stat()
        key = (str(path), st.st_size, st.st_mtime_ns)
        if key not in self._hashes:
            self._hashes[key] = sha256(path)
        return self._hashes[key]

    def _library(self) -> dict[str, str]:
        """曲库里每首的内容 → 歌的编号（文件夹名）。详情里写了「音频SHA256」就用它，没写的现算一次。"""
        found = {}
        for d in self.lib.iterdir() if self.lib.is_dir() else ():
            info = d / INFO
            if d.name.startswith('.') or not info.is_file():
                continue
            try:
                j = json.loads(info.read_text(encoding='utf-8'))
                sha = j.get('音频SHA256') or self._sha(d / str(j.get('音频文件') or ''))
            except (OSError, ValueError, AttributeError):
                continue
            found[str(sha)] = d.name
        return found

    def _results(self) -> dict:
        try:
            data = json.loads(self.results_file.read_text(encoding='utf-8'))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}


def handle(importer: Importer, path: str, body: dict, refresh) -> tuple[int, dict]:
    """添加音乐的写动作：/jianying 从剪映缓存找新歌、/add 加进曲库、/clear 清掉这一批。回的内容都带上这一批现在的样子。"""
    try:
        if path.endswith('/jianying'):
            found = importer.from_jianying()
            return 200, {'ok': True, 'found': len(found), 'jobs': importer.jobs()}
        if path.endswith('/clear'):
            importer.clear()
            return 200, {'ok': True, 'jobs': importer.jobs()}
        added, notes = importer.add(body.get('items'))
        refresh()
        result = {'ok': not notes, 'added': added, 'notes': notes, 'error': '；'.join(notes.values()), 'jobs': importer.jobs()}
        return 200 if added or not notes else 409, result
    except ImportRefused as e:
        return 409, {'ok': False, 'error': str(e), 'jobs': importer.jobs()}
