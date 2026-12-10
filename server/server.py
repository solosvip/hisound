#!/usr/bin/env python3
"""hiSound 的本机小服务：读曲库和音效库、给缩略图和波形、放音频、存星标、在访达里显示、改详情、换封面、删歌、添加新歌。
只监听 127.0.0.1，只用 Python 标准库。星标等记录存在 data/state.json，不写进曲库；
会改曲库的只有三处，都是维护者同意做的：删歌（真删除，工单-004，见 server/library_delete.py），
改歌名歌手专辑（改前备份、能恢复，工单-017，见 server/song_details.py），添加新歌（复制进曲库、原文件不动，工单-019，见 server/song_import.py）。
换封面不写曲库：记在封面池的分配记录里（工单-018）。
本机设置在 data/settings.json（不进仓库，改了要重启服务）：{"coverPool": "<图片文件夹>"} 打开封面池，见 server/cover_pool.py；
"jianyingMusic": "<文件夹>" 换添加音乐框里「剪映缓存」去哪找；
"sfxLibrary": "<文件夹>" 换音效库的位置（默认是曲库旁边的「音效」，只读，见 server/sfx_library.py；App 的设置框里能换，换了马上生效）。
用法：python3 -I server/server.py <曲库目录>      （也可以用环境变量 HISOUND_LIBRARY 指定）
然后用浏览器打开 http://127.0.0.1:4391/"""
import json
import os
import socketserver
import subprocess
import sys
import threading
import traceback
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote

ROOT = Path(__file__).resolve().parent.parent                      # 仓库根目录
sys.path.append(str(ROOT / 'server'))                               # 用 -I 启动时，Python 不会自动去本文件所在的文件夹找模块
from cover_pool import CoverPool  # noqa: E402
from http_files import FileReplies  # noqa: E402
from library_delete import DeleteRefused, record, remove_entry  # noqa: E402
from local_settings import LocalSettings  # noqa: E402
from media_cache import MediaCache  # noqa: E402
from moods import MoodBook, handle as mood_action  # noqa: E402
from recognizer import pick as pick_recognizer  # noqa: E402
from sfx_folder import sfx_folder_action  # noqa: E402
from sfx_library import PREFIX as SFX_PREFIX, SfxLibrary, public as public_sfx  # noqa: E402
from sfx_standard import INBOX, TAXONOMY  # noqa: E402
from song_archive import HOW_MANUAL  # noqa: E402
from song_import import ImportRefused, Importer, handle as import_action  # noqa: E402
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
SETTINGS = LocalSettings(DATA / 'settings.json')                     # 本机设置（不进仓库）
DELETED_LOG = DATA / 'deleted.log'                                  # 删除记录：什么时候删了哪首（只记名字）
DETAILS = SongDetails(DATA / 'backups')                             # 改详情前的备份（工单-017）
MEDIA = MediaCache(DATA / 'cache' / 'thumbs', DATA / 'cache' / 'peaks')   # 缩略图和波形的缓存
MAX_BODY = 16 * 1024
MAX_IMAGE = 30 * 1024 * 1024                                        # 换封面时传来的图片最大 30 MB（工单-018）
WRITES = ('/api/star', '/api/reveal', '/api/delete', '/api/moods', '/api/details', '/api/details/restore',
          '/api/cover/shuffle', '/api/cover/upload', '/api/cover/set', '/api/import/upload', '/api/import/jianying', '/api/import/add',
          '/api/import/clear', '/api/sfx/folder', '/api/sfx/reveal-folder')
_state_lock = threading.Lock()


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
        src = '手动确认' if '听歌识曲台' in how or how == HOW_MANUAL else '网易云指纹' if j.get('网易云歌曲编号') else 'QQ 音乐' if j.get('QQ音乐歌曲编号') else 'Shazam'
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


_pool_dir = SETTINGS.load().get('coverPool')
POOL = CoverPool(_pool_dir if isinstance(_pool_dir, str) and _pool_dir.strip() else None, DATA / 'cover-pool')


JIANYING = SETTINGS.folder('jianyingMusic', Path.home() / 'Movies' / 'JianyingPro' / 'User Data' / 'Cache' / 'music')   # 剪映专业版放用过的音乐的地方
IMPORTER = Importer(LIB, DATA, pick_recognizer(), JIANYING)       # 添加音乐（工单-019、020）
SFX = SfxLibrary(SETTINGS.folder('sfxLibrary', LIB.parent / '音效'), DATA / 'sfx-index.json')   # 音效库（工单-021，规格-06：和曲库并排）
SFX_WAIT = 1.0                                                      # 读音效库超过这么多秒，先回进度（工单-028）


def track(item_id):
    """试听、看波形的那一个：编号先找歌，再找音效。"""
    return songs_cached().get(item_id) or SFX.get(item_id)


def shown_path(folder: Path) -> str:
    """给界面看的位置：家目录写成 ~。"""
    home = str(Path.home())
    return '~' + str(folder)[len(home):] if str(folder).startswith(home + os.sep) else str(folder)


def image_type(f: Path) -> str:
    return {'.png': 'image/png', '.webp': 'image/webp'}.get(f.suffix.lower(), 'image/jpeg')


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


SOURCES = {'Shazam': 'Shazam 声音指纹', '网易云指纹': '网易云声音指纹', 'QQ 音乐': 'QQ 音乐搜索', '手动确认': '你听过以后确认的'}   # 详情没写识别方式时，来源这样说


def public_song(song, moods):
    """一首歌给界面的样子：去掉服务自己用的（_ 开头的），带上有没有封面、用的是哪张（换了封面，界面靠它不拿旧的缓存）、在哪些情绪里。"""
    return {k: v for k, v in song.items() if not k.startswith('_')} \
        | {'hasCover': song['hasCover'] or POOL.can_cover(song['id']), 'coverKey': POOL.key(song['id']),
           'moods': moods['songs'].get(song['id'], [])}


def change_cover(song, body, path):
    """详情框里换封面（工单-018）：shuffle 从封面池挑一张给框里预览，set 是点了保存、这首换成这张。回 (状态码, 回给界面的)。"""
    if path.endswith('/shuffle'):
        seen = [str(s) for s in body.get('seen')[-200:]] if isinstance(body.get('seen'), list) else []   # 留最近看的：最后一张是正在预览的
        fp = POOL.candidate(song['id'], seen)
        if not fp:
            return 409, {'ok': False, 'error': '封面池里没有别的图了' if POOL.folder else '没开封面池'}
        return 200, {'ok': True, 'image': fp}
    old = cover_of(song)
    if not POOL.choose(song['id'], str(body.get('image'))):
        return 409, {'ok': False, 'error': '这张图找不到了，再选一次试试'}
    if old and old != cover_of(song):
        MEDIA.forget_thumb(song, old)                                # 旧封面的缩略图不留着
    return 200, {'ok': True, 'song': public_song(song, MOODS.snapshot())}


def change_details(song, body, restore=False):
    """改详情或恢复（工单-017），改完让曲库缓存作废：曲库目录本身的修改时间不变，靠它判断会读到旧的。回 (状态码, 回给界面的)。"""
    try:
        if restore:
            DETAILS.restore(song['_audio'].parent)
        else:
            DETAILS.edit(song['_audio'].parent, body)
    except DetailsRefused as e:
        return 409, {'ok': False, 'error': str(e)}
    fresh = songs_cached(force=True).get(song['id'])
    if not fresh:
        return 409, {'ok': False, 'error': '改好了，但这首读不出来了（详情文件里的音频文件名不对？）'}
    return 200, {'ok': True, 'song': public_song(fresh, MOODS.snapshot()), 'edited': DETAILS.edited(fresh['_audio'].parent)}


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
        stale = MEDIA.files(song, (song['_cover'], POOL.cover_for(i, assign=False)))   # 先算好缓存在哪：文件删了就算不出来了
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


def delete_effects(ids, known):
    """真删除这些音效的文件（工单-004），再清掉星标和波形缓存，删除记录里记一行。回 (删掉的, {编号: 没删的原因})。"""
    done, notes = [], {}
    for i in ids:
        fx = known[i]
        stale = MEDIA.files(fx, ())                                 # 先算好缓存在哪：文件删了就算不出来了
        try:
            SFX.delete(i)
        except DeleteRefused as e:
            notes[i] = f"没删「{fx['name']}」：{e}"
            continue
        done.append(i)
        for step in (lambda: record(DELETED_LOG, '音效', fx['name'], fx['_audio'].relative_to(SFX.folder).as_posix()),
                     lambda: [f.unlink(missing_ok=True) for f in stale], lambda: set_stars([i], False)):
            try:
                step()
            except Exception:
                traceback.print_exc()
    return done, notes


class Handler(FileReplies, BaseHTTPRequestHandler):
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
                self.close_connection = True                        # 请求的内容可能没读完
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
                                    'stars': load_state()['stars'], 'moods': moods['moods'], 'nextMoodColor': moods['nextColor'],
                                    'coverPool': bool(POOL.folder)})
        if path == '/api/originals':                                # App 把歌、音效拖出窗口时拖原文件（规格-05）：编号 → 完整路径
            ids = parse_qs(self.path.partition('?')[2]).get('id', [])[:200]           # 也说曲库在哪：App 接上终端里开的服务时靠它认出是 hiSound、知道曲库
            return self._json(200, {'library': str(LIB), 'paths': {i: str(t['_audio']) for i in ids if (t := track(i))}})
        if path == '/api/settings':                                 # App 的设置框（规格-05）：现在用的曲库在哪（家目录写成 ~）
            return self._json(200, {'library': shown_path(LIB), 'sfxLibrary': shown_path(SFX.folder)})
        if path.startswith('/api/details/'):
            song = songs_cached().get(unquote(path[len('/api/details/'):]))
            if not song:
                return self._json(404, {'ok': False, 'error': '曲库里没有这首歌'})
            return self._json(200, {'edited': DETAILS.edited(song['_audio'].parent), 'how': song['_how'] or SOURCES[song['src']]})
        if path.startswith('/cover-image/'):                       # 换封面时框里预览的那张（还没保存）
            f = POOL.image(path[len('/cover-image/'):])
            return self._file(f, 'image/jpeg') if f else self._send(404, b'not found', 'text/plain')
        if path == '/api/sfx':                                      # 分类表给页面排左边栏（规格-06）；读得久先回进度（工单-028）
            items = SFX.peek(SFX_WAIT)
            base = {'folder': shown_path(SFX.folder), 'exists': SFX.folder.is_dir(), 'order': TAXONOMY, 'inbox': INBOX}
            if items is None:
                return self._json(200, {**base, 'reading': SFX.progress()})
            return self._json(200, {**base, 'effects': [public_sfx(x) for x in items.values()]})
        if path == '/api/import':
            return self._json(200, {'jobs': IMPORTER.jobs()})
        for prefix, find in (('/api/import/audio/', IMPORTER.audio), ('/api/import/cover/', IMPORTER.cover)):
            if path.startswith(prefix):                             # 待添加的那一首：试听、看封面
                f = find(unquote(path[len(prefix):]))
                if not f:
                    return self._send(404, b'not found', 'text/plain')
                return self._audio(f) if 'audio' in prefix else self._file(f, image_type(f))
        for prefix in ('/api/peaks/', '/audio/'):                  # 歌和音效都能试听、看波形
            if path.startswith(prefix):
                item = track(unquote(path[len(prefix):]))
                if not item:
                    return self._send(404, b'not found', 'text/plain')
                if prefix == '/audio/':
                    return self._audio(item['_audio'])
                return self._send(200, json.dumps(MEDIA.peaks(item)).encode(), cache='private, max-age=3600')
        for prefix in ('/thumb/', '/cover/'):
            if path.startswith(prefix):
                song = songs_cached().get(unquote(path[len(prefix):]))
                if not song:
                    return self._send(404, b'not found', 'text/plain')
                if prefix == '/thumb/':
                    f, ct = MEDIA.thumb(song, cover_of(song))
                else:
                    f = cover_of(song)
                    ct = image_type(f) if f else None
                if not f:
                    return self._send(404, b'no cover', 'text/plain')
                return self._file(f, ct)
        found = web_files.find(ROOT / 'web', unquote(path))         # 界面用的样式、脚本、图标
        if found:
            return self._file(*found)
        return self._send(404, b'not found', 'text/plain')

    def _post(self):
        path = self.path.split('?', 1)[0]
        if not self._host_ok() or path not in WRITES or (self.headers.get('Origin') or '') not in ORIGINS:
            self.close_connection = True                            # 没读的内容还留在连接里，不能接着用这条连接
            return self._send(403, b'forbidden', 'text/plain')
        if path == '/api/cover/upload':
            return self._json(*self._upload())
        if path == '/api/import/upload':
            return self._json(*self._import_upload())
        n = self._length()
        if n <= 0 or n > MAX_BODY:
            self.close_connection = True
            return self._json(413, {'ok': False, 'error': '内容大小不对'})
        try:
            body = json.loads(self.rfile.read(n).decode('utf-8'))
            assert isinstance(body, dict)
        except (ValueError, AssertionError):
            return self._json(400, {'ok': False, 'error': '不是有效的 JSON'})
        if path == '/api/moods':
            return self._json(*mood_action(MOODS, body, songs_cached()))
        if path.startswith('/api/import/'):
            return self._json(*import_action(IMPORTER, path, body, refresh=lambda: songs_cached(force=True)))
        if path.startswith('/api/sfx/'):
            return self._json(*sfx_folder_action(path, body, SFX, LIB, SETTINGS, shown_path))
        raw_ids = body.get('ids') if isinstance(body.get('ids'), list) else [body.get('id')]
        known, asked = songs_cached(), [str(i) for i in raw_ids[:200]]
        effects = any(i.startswith(SFX_PREFIX) for i in asked) and path in ('/api/star', '/api/reveal', '/api/delete')
        if effects:                                                 # 音效也能打星标、在访达中显示、永久删除（工单-021、004）
            known = known | {i: fx for i, fx in SFX.items().items() if i in asked}
        ids = [i for i in asked if i in known]
        if not ids:
            return self._json(404, {'ok': False, 'error': '音效库里没有这个音效' if effects else '曲库里没有这首歌'})
        if path == '/api/star':
            return self._json(200, {'ok': True, 'stars': set_stars(ids, bool(body.get('on')))})
        if path in ('/api/details', '/api/details/restore'):                # 一次只改一首
            return self._json(*change_details(known[ids[0]], body, restore=path.endswith('/restore')))
        if path.startswith('/api/cover/'):
            return self._json(*change_cover(known[ids[0]], body, path))
        if path == '/api/delete':
            done, notes = delete_songs([i for i in ids if not i.startswith(SFX_PREFIX)], known)
            gone, why = delete_effects([i for i in ids if i.startswith(SFX_PREFIX)], known)
            done, notes = done + gone, notes | why
            # deleted：已经不在曲库里的；notes：没删的原因，或者删掉了但有文件没删干净的说明。一首都没删成回 409
            return self._json(200 if done else 409, {'ok': not notes, 'deleted': done, 'notes': notes, 'error': '；'.join(notes.values())})
        # 在访达里显示：只把已核对过的曲库内路径交给 open -R（不经过 shell）；多首会一起选中，方便整批拖走
        r = subprocess.run(['/usr/bin/open', '-R'] + [str(known[i]['_audio']) for i in ids[:50]], capture_output=True, timeout=15)
        return self._json(200 if r.returncode == 0 else 500, {'ok': r.returncode == 0})


    def _length(self):
        """请求里说的内容长度；没写、不是数字都当 0（回「内容大小不对」，不是服务出错）。"""
        try:
            return int(self.headers.get('Content-Length') or 0)
        except ValueError:
            return 0

    def _upload(self):
        """「选图片…」和拖图（工单-018）：图片原样传来，存成封面池的副本，回编号给框里预览；点保存才换。回 (状态码, 回给界面的)。"""
        n = self._length()
        if n <= 0 or n > MAX_IMAGE:
            self.close_connection = True                            # 没读的内容还留在连接里，不能接着用这条连接
            return 413, {'ok': False, 'error': '图片太大了，最多 30 MB' if n > 0 else '没收到图片'}
        fp = POOL.adopt(self.rfile.read(n))
        return (200, {'ok': True, 'image': fp}) if fp else (415, {'ok': False, 'error': '这个文件打不开，不是图片？'})


    def _import_upload(self):
        """添加音乐：拖进来、选的一个文件原样传来（文件名在地址的 name= 里），存好排进去认。回 (状态码, 回给界面的)。"""
        name = (parse_qs(self.path.split('?', 1)[1]) if '?' in self.path else {}).get('name', [''])[0]
        try:
            return 200, {'ok': True, 'job': IMPORTER.upload(name, self.rfile, self._length())}
        except ImportRefused as e:
            self.close_connection = True                            # 可能没读完：不能接着用这条连接
            return 409, {'ok': False, 'error': str(e)}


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
    POOL.prune()                                                    # 上次换封面时看过没选的副本：开始接请求之前清，不会清掉这次刚挑的
    IMPORTER.clean()                                                # 上次添加音乐没加的存档、曲库里加到一半的隐藏文件夹
    threading.Thread(target=warm_covers, daemon=True).start()
    SFX.peek(0)                                                     # 一启动就在后台读音效库（工单-028）
    threading.Thread(target=lambda: [MEDIA.warm(list(src().values())) for src in (songs_cached, SFX.items)], daemon=True).start()   # 先歌后音效
    print(f'hiSound 已启动：http://127.0.0.1:{PORT}/   曲库：{LIB}（{len(songs_cached())} 首）', flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
