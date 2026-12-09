#!/usr/bin/env python3
"""hiSound 的本机小服务：读曲库、给缩略图和波形、放音频、存星标、在访达里显示、改详情、删歌。
只监听 127.0.0.1，只用 Python 标准库。星标等记录存在 data/state.json，不写进曲库；
会改曲库的只有两处，都是维护者同意做的：删歌（真删除，工单-004，见 server/library_delete.py），
改歌名歌手专辑（改前备份、能恢复，工单-017，见 server/song_details.py）。
本机设置在 data/settings.json（不进仓库，改了要重启服务）：{"coverPool": "<图片文件夹>"} 打开封面池，见 server/cover_pool.py。
用法：python3 -I server/server.py <曲库目录>      （也可以用环境变量 HISOUND_LIBRARY 指定）
然后用浏览器打开 http://127.0.0.1:4391/"""
import array
import hashlib
import json
import os
import shutil
import socketserver
import subprocess
import sys
import threading
import traceback
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent                      # 仓库根目录
sys.path.append(str(ROOT / 'server'))                               # 用 -I 启动时，Python 不会自动去本文件所在的文件夹找模块
from cover_pool import CoverPool  # noqa: E402
from library_delete import DeleteRefused, record, remove_entry  # noqa: E402
from moods import MoodBook, handle as mood_action  # noqa: E402
from song_details import DetailsRefused, SongDetails  # noqa: E402
import web_files  # noqa: E402
LIB_ARG = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('HISOUND_LIBRARY', '')
LIB = Path(LIB_ARG).expanduser()
DATA = Path(os.environ.get('HISOUND_DATA') or ROOT / 'data')         # 星标、缓存等运行记录，不进版本库
PORT = int(os.environ.get('HISOUND_PORT') or 4391)
HOSTS = {f'127.0.0.1:{PORT}', f'localhost:{PORT}'}
ORIGINS = {f'http://{h}' for h in HOSTS}
STATE = DATA / 'state.json'
MOODS = MoodBook(DATA / 'moods.json')                               # 情绪：维护者自己起名的分类（工单-008）
SETTINGS = DATA / 'settings.json'
DELETED_LOG = DATA / 'deleted.log'                                  # 删除记录：什么时候删了哪首（只记名字）
DETAILS = SongDetails(DATA / 'backups')                             # 改详情前的备份（工单-017）
CACHE = DATA / 'cache' / 'thumbs'
PEAKS = DATA / 'cache' / 'peaks'
BINS = 120
FFMPEG = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
THUMB_PX = 440                                   # 卡片约 180pt，retina 两倍还有余量
MAX_BODY = 16 * 1024
_state_lock = threading.Lock()
_thumb_locks = {}
_thumb_guard = threading.Lock()


def scan():
    """读曲库：每个含「歌曲详情.json」的子文件夹是一首歌。返回 {id: 记录}，id 就是文件夹名。"""
    songs = {}
    for d in sorted(LIB.iterdir()):
        info = d / '歌曲详情.json'
        if d.name.startswith('.') or not d.is_dir() or not info.is_file():   # 隐藏文件夹不算歌（比如删到一半剩下的「.删除中-…」）
            continue
        try:
            j = json.loads(info.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        audio, cover = d / str(j.get('音频文件') or ''), d / str(j.get('封面文件') or '')
        if not audio.is_file():
            continue
        try:
            added = datetime.fromisoformat(j['识别时间']).timestamp()
        except (KeyError, ValueError, TypeError):
            added = d.stat().st_mtime
        how = str(j.get('识别方式') or '')
        src = '手动确认' if '听歌识曲台' in how else '网易云指纹' if j.get('网易云歌曲编号') else 'QQ 音乐' if j.get('QQ音乐歌曲编号') else 'Shazam'
        songs[d.name] = {
            'id': d.name, 'title': str(j.get('歌名') or d.name), 'artist': str(j.get('歌手') or ''), 'album': str(j.get('专辑') or ''),
            'date': str(j.get('发行日期') or '')[:10], 'dur': float(j.get('音频时长秒数') or 0), 'added': added, 'src': src,
            'file': audio.name, 'size': audio.stat().st_size, 'hasCover': cover.is_file(), '_how': how,
            '_audio': audio, '_cover': cover if cover.is_file() else None,
        }
    return songs


_scan_cache = {'stamp': None, 'songs': {}}
_scan_lock = threading.Lock()


def songs_cached(force=False):
    """缩略图、音频这类高频请求用缓存；曲库目录一变（加歌、删歌）或强制刷新就重读。"""
    stamp = LIB.stat().st_mtime_ns
    with _scan_lock:
        if force or _scan_cache['stamp'] != stamp:
            _scan_cache.update(stamp=stamp, songs=scan())
        return _scan_cache['songs']


def load_settings():
    """本机设置：读不出来就当没设，并在服务日志里说一声（界面会照旧显示歌曲自带的封面）。"""
    try:
        s = json.loads(SETTINGS.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        s = None
    if not isinstance(s, dict):
        print(f'本机设置 {SETTINGS} 读不出来（要是 JSON 对象），先按没设处理', file=sys.stderr)
        return {}
    return s


_pool_dir = load_settings().get('coverPool')
POOL = CoverPool(_pool_dir if isinstance(_pool_dir, str) and _pool_dir.strip() else None, DATA / 'cover-pool')


def cover_of(song):
    """这首歌显示哪张封面：设了封面池就用池里分给它的那张，否则（或池里没图）用歌曲自带的。"""
    return POOL.cover_for(song['id']) or song['_cover']


def warm_covers():
    """服务启动后在后台把每首歌的封面先分好，用户翻到时不用等（没设封面池就什么也不做）。
    每分一首前再看一眼它还在不在曲库里：分的途中被删掉的歌，不该再占一张图。"""
    POOL.warm(i for i in list(songs_cached()) if i in songs_cached())


def load_state():
    try:
        s = json.loads(STATE.read_text(encoding='utf-8'))
        return {'stars': {k: float(v) for k, v in dict(s.get('stars') or {}).items()}}
    except (OSError, ValueError, TypeError, AttributeError):
        return {'stars': {}}


def save_state(s):
    STATE.parent.mkdir(parents=True, exist_ok=True)                # 全新安装时 data/ 还不存在
    tmp = STATE.with_suffix('.tmp')
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding='utf-8')
    os.replace(tmp, STATE)                                          # 原子替换，写到一半断电也不会留下半个文件


def public_song(song, moods):
    """一首歌给界面的样子：去掉服务自己用的（_ 开头的），带上有没有封面、在哪些情绪里。"""
    return {k: v for k, v in song.items() if not k.startswith('_')} \
        | {'hasCover': song['hasCover'] or POOL.can_cover(song['id']), 'moods': moods['songs'].get(song['id'], [])}


def change_details(song, body, restore=False):
    """改详情或恢复（工单-017），改完让曲库缓存作废：曲库目录本身的修改时间不变，靠它判断会读到旧的。回 (状态码, 回给界面的)。"""
    try:
        if restore:
            DETAILS.restore(song['_audio'].parent)
        else:
            DETAILS.edit(song['_audio'].parent, {k: body[k] for k in ('title', 'artist', 'album') if k in body})
    except DetailsRefused as e:
        return 409, {'ok': False, 'error': str(e)}
    fresh = songs_cached(force=True).get(song['id'])
    if not fresh:
        return 409, {'ok': False, 'error': '改好了，但这首读不出来了（详情文件里的音频文件名不对？）'}
    return 200, {'ok': True, 'song': public_song(fresh, MOODS.snapshot()), 'edited': DETAILS.edited(fresh['_audio'].parent)}


def cache_key(song, src):
    """缩略图、波形缓存的文件名：歌的编号 + 源文件的修改时间。源文件一换，缓存自然作废。"""
    return hashlib.sha1(f"{song['id']}|{src.stat().st_mtime_ns}".encode()).hexdigest()[:20]


def cache_files(song):
    """这首歌在 hiSound 缓存里的文件：波形，以及自带封面和封面池那张各自的缩略图（开封面池前后的都算）。不现分封面。"""
    files = []
    for src, folder, suffix in ((song['_audio'], PEAKS, '.json'), (song['_cover'], CACHE, '.jpg'),
                                (POOL.cover_for(song['id'], assign=False), CACHE, '.jpg')):
        try:
            if src:
                files.append(folder / f'{cache_key(song, src)}{suffix}')
        except OSError:
            pass                                                  # 源文件已经不在了，算不出缓存名
    return files


def set_stars(ids, on):
    with _state_lock:
        st = load_state()
        for i in ids:
            if on:
                st['stars'][i] = datetime.now().timestamp()
            else:
                st['stars'].pop(i, None)
        save_state(st)
    return st['stars']


def delete_songs(ids, known):
    """真删除这些歌（工单-004）：删掉曲库里的整个文件夹，再清掉 hiSound 自己的记录——星标、缩略图和波形缓存、
    封面池的分配（那张图放回池里）、改详情前的备份。每删一首在删除记录里记一行。
    返回 (已经不在曲库里的, {编号: 没删的原因，或删掉了但有文件没删干净的说明})。善后出错只记进服务日志，不算没删成。"""
    done, notes = [], {}
    for i in ids:
        song = known[i]
        stale = cache_files(song)                                 # 先算好缓存在哪：文件删了就算不出来了
        try:
            leftover = remove_entry(LIB, LIB / i)
        except DeleteRefused as e:
            notes[i] = f"没删「{song['title']}」：{e}"
            continue
        done.append(i)
        if leftover:
            notes[i] = f"「{song['title']}」已经从曲库里删掉，但{leftover}"
        for step in (lambda: record(DELETED_LOG, '音乐', f"{song['title']} - {song['artist'] or '未知歌手'}", i),
                     lambda: [f.unlink(missing_ok=True) for f in stale], lambda: POOL.release(i), lambda: DETAILS.forget(i)):
            try:
                step()
            except Exception:
                traceback.print_exc()
    if done:
        for step in (lambda: set_stars(done, False), lambda: MOODS.forget(done)):
            try:
                step()
            except Exception:
                traceback.print_exc()
    return done, notes


def thumb_for(song):
    """缩略图：第一次用 sips 缩成 JPEG 存进 .cache，之后直接读。失败就退回原图。"""
    src = cover_of(song)
    if not src:
        return None, None
    out = CACHE / f'{cache_key(song, src)}.jpg'
    key = out.stem
    if out.is_file():
        return out, 'image/jpeg'
    with _thumb_guard:
        lock = _thumb_locks.setdefault(key, threading.Lock())
    with lock:
        if not out.is_file():
            CACHE.mkdir(parents=True, exist_ok=True)
            tmp = CACHE / f'{key}.tmp.jpg'
            r = subprocess.run(['/usr/bin/sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '82', '-Z', str(THUMB_PX), str(src), '--out', str(tmp)],
                               capture_output=True, timeout=30)
            if r.returncode == 0 and tmp.is_file():
                os.replace(tmp, out)
            else:
                tmp.unlink(missing_ok=True)
                return src, 'image/png' if src.suffix.lower() == '.png' else 'image/jpeg'
    return out, 'image/jpeg'


def peaks_for(song):
    """波形：解码成 8 kHz 单声道，切成 BINS 段取均方根，再以第 97 百分位为满格归一，存成 0~100 的整数列表。"""
    src = song['_audio']
    out = PEAKS / f'{cache_key(song, src)}.json'
    key = out.stem
    if out.is_file():
        return json.loads(out.read_text(encoding='utf-8'))
    with _thumb_guard:
        lock = _thumb_locks.setdefault('p' + key, threading.Lock())
    with lock:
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
        PEAKS.mkdir(parents=True, exist_ok=True)
        tmp = PEAKS / f'{key}.tmp'
        tmp.write_text(json.dumps(res), encoding='utf-8')
        os.replace(tmp, out)
        return res


def warm_peaks():
    """后台把全部波形预先算好（低优先级、3 个线程），第一次打开列表就不用等。"""
    from concurrent.futures import ThreadPoolExecutor
    try:
        os.nice(10)
    except OSError:
        pass
    songs = list(songs_cached().values())
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda s: _safe(peaks_for, s), songs))


def _safe(fn, *a):
    try:
        return fn(*a)
    except Exception:
        return None


class Handler(BaseHTTPRequestHandler):
    server_version = 'hiSound'
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body=b'', ctype='application/json; charset=utf-8', extra=None, cache='no-store'):
        self._replied = True
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        if code != 304:                                             # 304 不带内容，也不许写「长度 0」
            self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', cache)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode('utf-8'))

    def _host_ok(self):
        return (self.headers.get('Host') or '') in HOSTS            # 挡掉 DNS 重绑定

    def _guard(self, handle):
        """处理一个请求；没预料到的错误记进服务日志并回 500，不让连接一声不响地断掉。"""
        self._replied = False
        try:
            handle()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            traceback.print_exc()
            if self._replied:
                self.close_connection = True                        # 已经开始回了，只能断开
            else:
                self._json(500, {'ok': False, 'error': '服务出错了，详情见服务日志'})

    def do_HEAD(self):
        self._guard(self._get)

    def do_GET(self):
        self._guard(self._get)

    def do_POST(self):
        self._guard(self._post)

    def _get(self):
        if not self._host_ok():
            return self._send(403, b'forbidden', 'text/plain')
        path = self.path.split('?', 1)[0]
        if path in ('/', '/index.html'):
            return self._send(200, (ROOT / 'web' / 'index.html').read_bytes(), 'text/html; charset=utf-8')
        if path == '/new':                                          # 新页面做的时候放在这里，做齐后换到了首页（工单-011）：旧书签转到首页
            return self._send(302, b'', 'text/plain', {'Location': '/'})
        if path == '/api/songs':
            songs = songs_cached(force=True)
            total_dur = sum(s['dur'] for s in songs.values())
            moods = MOODS.snapshot()
            public = [public_song(s, moods) for s in songs.values()]
            return self._json(200, {'songs': public, 'hours': round(total_dur / 3600, 1), 'bytes': sum(s['size'] for s in songs.values()),
                                    'stars': load_state()['stars'], 'moods': moods['moods'], 'nextMoodColor': moods['nextColor']})
        if path.startswith('/api/details/'):
            song = songs_cached().get(unquote(path[len('/api/details/'):]))
            if not song:
                return self._json(404, {'ok': False, 'error': '曲库里没有这首歌'})
            return self._json(200, {'edited': DETAILS.edited(song['_audio'].parent), 'how': song['_how']})
        if path.startswith('/api/peaks/'):
            song = songs_cached().get(unquote(path[len('/api/peaks/'):]))
            if not song:
                return self._send(404, b'not found', 'text/plain')
            return self._send(200, json.dumps(peaks_for(song)).encode(), cache='private, max-age=3600')
        for prefix in ('/audio/', '/thumb/', '/cover/'):
            if path.startswith(prefix):
                song = songs_cached().get(unquote(path[len(prefix):]))
                if not song:
                    return self._send(404, b'not found', 'text/plain')
                if prefix == '/audio/':
                    return self._audio(song['_audio'])
                if prefix == '/thumb/':
                    f, ct = thumb_for(song)
                else:
                    f = cover_of(song)
                    ct = 'image/png' if f and f.suffix.lower() == '.png' else 'image/jpeg'
                if not f:
                    return self._send(404, b'no cover', 'text/plain')
                return self._file(f, ct)
        found = web_files.find(ROOT / 'web', unquote(path))         # 界面用的样式、脚本、图标
        if found:
            return self._file(*found)
        return self._send(404, b'not found', 'text/plain')

    def _file(self, f, ct):
        """封面图、界面文件：浏览器每次带着上回的标记（ETag）问一句，没变回 304、不重传；换了封面（比如开了封面池）、改了界面马上看到新的。"""
        st = f.stat()
        tag = '"' + hashlib.sha1(f'{f}|{st.st_size}|{st.st_mtime_ns}'.encode()).hexdigest()[:16] + '"'
        if self.headers.get('If-None-Match') == tag:
            return self._send(304, b'', ct, {'ETag': tag}, cache='private, no-cache')
        return self._send(200, f.read_bytes(), ct, {'ETag': tag}, cache='private, no-cache')

    def _audio(self, f):
        size = f.stat().st_size
        start, end, code = 0, size - 1, 200
        rng = self.headers.get('Range')
        if rng and rng.startswith('bytes=') and ',' not in rng:
            a, _, b = rng[6:].partition('-')
            try:
                if a == '':
                    start, end = max(0, size - int(b)), size - 1
                else:
                    start = int(a)
                    end = min(int(b), size - 1) if b else size - 1
            except ValueError:
                return self._send(416, b'', 'text/plain', {'Content-Range': f'bytes */{size}'})
            if start > end or start >= size:
                return self._send(416, b'', 'text/plain', {'Content-Range': f'bytes */{size}'})
            code = 206
        length = end - start + 1
        self._replied = True
        self.send_response(code)
        self.send_header('Content-Type', 'audio/mp4')
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(length))
        self.send_header('Cache-Control', 'no-store')
        if code == 206:
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.end_headers()
        if self.command == 'HEAD':
            return
        with f.open('rb') as fh:
            fh.seek(start)
            left = length
            while left > 0:
                chunk = fh.read(min(64 * 1024, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def _post(self):
        path = self.path.split('?', 1)[0]
        if not self._host_ok() or path not in ('/api/star', '/api/reveal', '/api/delete', '/api/moods', '/api/details', '/api/details/restore') \
                or (self.headers.get('Origin') or '') not in ORIGINS:
            return self._send(403, b'forbidden', 'text/plain')
        n = int(self.headers.get('Content-Length') or 0)
        if n <= 0 or n > MAX_BODY:
            return self._json(413, {'ok': False, 'error': '内容大小不对'})
        try:
            body = json.loads(self.rfile.read(n).decode('utf-8'))
            assert isinstance(body, dict)
        except (ValueError, AssertionError):
            return self._json(400, {'ok': False, 'error': '不是有效的 JSON'})
        if path == '/api/moods':
            return self._json(*mood_action(MOODS, body, songs_cached()))
        raw_ids = body.get('ids') if isinstance(body.get('ids'), list) else [body.get('id')]
        known = songs_cached()
        ids = [str(i) for i in raw_ids[:200] if str(i) in known]
        if not ids:
            return self._json(404, {'ok': False, 'error': '曲库里没有这首歌'})
        if path == '/api/star':
            return self._json(200, {'ok': True, 'stars': set_stars(ids, bool(body.get('on')))})
        if path in ('/api/details', '/api/details/restore'):                # 一次只改一首
            return self._json(*change_details(known[ids[0]], body, restore=path.endswith('/restore')))
        if path == '/api/delete':
            done, notes = delete_songs(ids, known)
            # deleted：已经不在曲库里的；notes：没删的原因，或者删掉了但有文件没删干净的说明。一首都没删成回 409
            return self._json(200 if done else 409, {'ok': not notes, 'deleted': done, 'notes': notes, 'error': '；'.join(notes.values())})
        # 在访达里显示：只把已核对过的曲库内路径交给 open -R（不经过 shell）；多首会一起选中，方便整批拖走
        r = subprocess.run(['/usr/bin/open', '-R'] + [str(known[i]['_audio']) for i in ids[:50]], capture_output=True, timeout=15)
        return self._json(200 if r.returncode == 0 else 500, {'ok': r.returncode == 0})


class LocalServer(ThreadingHTTPServer):
    """标准库的 HTTPServer 绑好端口后会反查 127.0.0.1 的主机名，查完才开始监听；DNS 慢时（断网、代理接管 DNS）要卡几十秒。
    这里不反查，主机名就用地址本身。"""

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def main():
    if not LIB_ARG:
        sys.exit('请指定曲库目录：python3 -I server/server.py <曲库目录>\n（每首歌一个文件夹，里面有「歌曲详情.json」、音频和封面，格式见 README）')
    if not LIB.is_dir():
        sys.exit(f'找不到曲库目录：{LIB}')
    try:
        srv = LocalServer(('127.0.0.1', PORT), Handler)
    except OSError:
        sys.exit(f'端口 {PORT} 已被占用（可能已经在运行）：直接打开 http://127.0.0.1:{PORT}/')
    srv.daemon_threads = True
    threading.Thread(target=warm_covers, daemon=True).start()
    threading.Thread(target=warm_peaks, daemon=True).start()
    print(f'hiSound 已启动：http://127.0.0.1:{PORT}/   曲库：{LIB}（{len(songs_cached())} 首）', flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
