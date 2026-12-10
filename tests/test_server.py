"""本机小服务的回归测试：用一个临时曲库真的启动服务，再用 HTTP 去问它。只用标准库。"""
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import quote

from tests.images import make_png

SERVER = Path(__file__).resolve().parent.parent / 'server' / 'server.py'


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def make_library(root: Path):
    """两首歌：甲有封面（可能是真音频），乙没有封面。"""
    a = root / '甲'
    a.mkdir()
    audio = a / 'a.m4a'
    if shutil.which('ffmpeg'):
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=2', '-c:a', 'aac', str(audio)], check=True)
    else:
        audio.write_bytes(b'0' * 4096)
    (a / '封面.jpg').write_bytes(b'\xff\xd8\xff\xe0jpeg')
    (a / '歌曲详情.json').write_text(json.dumps({'歌名': '甲', '歌手': '歌手甲', '专辑': '专辑甲', '发行日期': '2020-01-02',
        '音频文件': 'a.m4a', '封面文件': '封面.jpg', '音频时长秒数': 2.0, '识别时间': '2026-01-02T03:04:05', '识别方式': 'Shazam'}, ensure_ascii=False), encoding='utf-8')
    b = root / '乙'
    b.mkdir()
    (b / 'b.m4a').write_bytes(b'1' * 2048)
    (b / '歌曲详情.json').write_text(json.dumps({'歌名': '乙', '音频文件': 'b.m4a', '封面文件': '封面.jpg', '音频时长秒数': 3.0}, ensure_ascii=False), encoding='utf-8')


class StartupTest(unittest.TestCase):
    def test_startup_does_not_wait_for_reverse_dns(self):
        """标准库的 HTTPServer 绑好端口后会反查 127.0.0.1 的主机名，查完才开始监听。DNS 慢时服务迟迟打不开：
        2026-12-06 GitHub 的 Mac 检查机上卡过 30 秒以上，端口一直是「已占用、没在听」。这里让反查睡 60 秒，服务仍要几秒内打开。"""
        tmp = Path(tempfile.mkdtemp(prefix='hisound-dns-'))
        (tmp / 'lib').mkdir()
        port = free_port()
        env = {**os.environ, 'HISOUND_LIBRARY': str(tmp / 'lib'), 'HISOUND_DATA': str(tmp / 'data'), 'HISOUND_PORT': str(port)}
        slow_dns = ('import runpy, socket, time\n'
                    'socket.getfqdn = lambda *a, **k: time.sleep(60)\n'
                    'socket.gethostbyaddr = lambda *a, **k: time.sleep(60)\n'
                    f'runpy.run_path({str(SERVER)!r}, run_name="__main__")\n')
        proc = subprocess.Popen([sys.executable, '-I', '-c', slow_dns], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                try:
                    socket.create_connection(('127.0.0.1', port), 0.2).close()
                    return
                except OSError:
                    time.sleep(0.1)
            self.fail('DNS 慢时服务 10 秒内没开始监听：启动时还在反查主机名')
        finally:
            proc.kill()
            proc.wait(5)
            proc.stderr.close()
            shutil.rmtree(tmp, ignore_errors=True)


class RunningServer(unittest.TestCase):
    """底座：用临时曲库起一个服务，测试用 call() 去问它。子类在 prepare() 里布置启动前要有的东西（比如本机设置）。"""

    @classmethod
    def prepare(cls):
        pass

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='hisound-test-'))
        cls.lib = cls.tmp / 'lib'
        cls.lib.mkdir()
        make_library(cls.lib)
        cls.prepare()
        cls.port = free_port()
        fake = cls.tmp / 'fake-shazam.json'                       # 测试一律用不联网的假识别（查表，见 server/recognizer.py 的 FakeShazam）
        if not fake.exists():
            fake.write_text('{}')
        env = {**os.environ, 'HISOUND_LIBRARY': str(cls.lib), 'HISOUND_DATA': str(cls.tmp / 'data'), 'HISOUND_PORT': str(cls.port),
               'HISOUND_FAKE_SHAZAM': str(fake)}
        cls.proc = subprocess.Popen([sys.executable, '-I', str(SERVER)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        last_error = None
        for _ in range(100):
            try:
                socket.create_connection(('127.0.0.1', cls.port), 0.2).close()
                return
            except OSError as error:
                last_error = error
                time.sleep(0.1)
        code = cls.proc.poll()
        cls.proc.kill()
        state = '还在运行' if code is None else f'已退出（退出码 {code}）'
        opened = len(os.listdir('/dev/fd')) if os.path.isdir('/dev/fd') else '读不到'
        raise RuntimeError(f'服务没有在 10 秒内启动（服务进程{state}；最后一次连接错误：{last_error!r}；本进程打开的文件数：{opened}）：'
                           + cls.proc.stderr.read().decode(errors='replace'))

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(5)
        cls.proc.stderr.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def call(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        h = dict(headers or {})
        if body is not None:
            body = json.dumps(body).encode()
            h.setdefault('Content-Type', 'application/json')
        c.request(method, quote(path, safe='/%?=&:'), body=body, headers=h)       # 中文歌名要先转成 %xx 才能放进网址
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, dict(r.getheaders()), data

    @property
    def origin(self):
        return f'http://127.0.0.1:{self.port}'


class ServerTest(RunningServer):
    def test_lists_songs_with_metadata(self):
        code, _, data = self.call('GET', '/api/songs')
        self.assertEqual(code, 200)
        songs = {s['id']: s for s in json.loads(data)['songs']}
        self.assertEqual(set(songs), {'甲', '乙'})
        self.assertEqual((songs['甲']['title'], songs['甲']['artist'], songs['甲']['hasCover']), ('甲', '歌手甲', True))
        self.assertFalse(songs['乙']['hasCover'])
        self.assertEqual(songs['乙']['artist'], '')

    def test_cover_without_pool_is_the_songs_own(self):
        code, _, data = self.call('GET', '/cover/甲')
        self.assertEqual((code, data), (200, (self.lib / '甲' / '封面.jpg').read_bytes()))
        self.assertEqual(self.call('GET', '/cover/乙')[0], 404)

    def test_audio_range_returns_partial_content(self):
        size = (self.lib / '乙' / 'b.m4a').stat().st_size
        code, h, data = self.call('GET', '/audio/乙', headers={'Range': 'bytes=10-19'})
        self.assertEqual(code, 206)
        self.assertEqual(h['Content-Range'], f'bytes 10-19/{size}')
        self.assertEqual(len(data), 10)

    def test_unknown_song_and_path_traversal_are_404(self):
        for p in ('/audio/不存在', '/audio/..%2F..%2Fetc%2Fpasswd', '/thumb/不存在', '/api/peaks/不存在'):
            self.assertEqual(self.call('GET', p)[0], 404, p)

    def test_home_is_the_new_page_and_its_files(self):
        for path in ('/', '/index.html'):
            with self.subTest(path=path):
                code, headers, body = self.call('GET', path)
                self.assertEqual((code, headers['Content-Type']), (200, 'text/html; charset=utf-8'))
                self.assertIn(b'/app/main.js', body)
        code, headers, _ = self.call('GET', '/new')
        self.assertEqual((code, headers['Location']), (302, '/'), '新页面以前的地址转到首页')
        for path, kind in (('/tokens.css', 'text/css'), ('/components.css', 'text/css'), ('/dialogs.css', 'text/css'), ('/app/main.js', 'text/javascript')):
            with self.subTest(path=path):
                code, headers, _ = self.call('GET', path)
                self.assertEqual((code, headers['Content-Type'].split(';')[0]), (200, kind))
        code, headers, _ = self.call('GET', '/app/main.js', headers={'If-None-Match': self.call('GET', '/app/main.js')[1]['ETag']})
        self.assertEqual(code, 304, '没改过的界面文件不重传')
        for path in ('/app.html', '/../server/server.py', '/%2e%2e/server/server.py', '/app/%2e%2e/%2e%2e/README.md', '/.gitignore'):
            with self.subTest(path=path):
                self.assertEqual(self.call('GET', path)[0], 404)

    def test_settings_say_which_library_is_open(self):
        """App 的设置框（规格-05）显示现在用的曲库：家目录里的写成 ~ 开头，别的照原样。"""
        code, _, data = self.call('GET', '/api/settings')
        self.assertEqual(code, 200)
        self.assertEqual(Path(json.loads(data)['library']).expanduser().resolve(), self.lib.resolve())

    def test_wrong_host_is_rejected(self):
        self.assertEqual(self.call('GET', '/api/songs', headers={'Host': f'evil.example:{self.port}'})[0], 403)

    def test_star_requires_matching_origin(self):
        self.assertEqual(self.call('POST', '/api/star', {'id': '甲', 'on': True})[0], 403)
        self.assertEqual(self.call('POST', '/api/star', {'id': '甲', 'on': True}, {'Origin': 'http://evil.example'})[0], 403)

    def test_star_and_unstar_persist(self):
        hdr = {'Origin': self.origin}
        code, _, data = self.call('POST', '/api/star', {'id': '甲', 'on': True}, hdr)
        self.assertEqual(code, 200)
        self.assertIn('甲', json.loads(data)['stars'])
        self.assertIn('甲', json.loads(self.call('GET', '/api/songs')[2])['stars'])
        self.call('POST', '/api/star', {'ids': ['甲'], 'on': False}, hdr)
        self.assertNotIn('甲', json.loads(self.call('GET', '/api/songs')[2])['stars'])

    def test_star_unknown_song_is_404(self):
        self.assertEqual(self.call('POST', '/api/star', {'id': '不存在', 'on': True}, {'Origin': self.origin})[0], 404)

    def test_star_works_on_fresh_install_without_data_dir(self):
        # 全新克隆、还没生成过任何缓存时 data/ 不存在；以前第一次点星标会让服务断开连接
        data = self.tmp / 'data'
        shutil.rmtree(data, ignore_errors=True)
        code, _, body = self.call('POST', '/api/star', {'id': '甲', 'on': True}, {'Origin': self.origin})
        self.assertEqual(code, 200)
        self.assertIn('甲', json.loads(body)['stars'])
        self.assertTrue((data / 'state.json').is_file())
        self.call('POST', '/api/star', {'id': '甲', 'on': False}, {'Origin': self.origin})

    def test_unexpected_error_returns_500_json_instead_of_disconnecting(self):
        # 数据目录的位置被一个普通文件占住，星标存不进去：服务要明确回一个错误，而不是直接断开连接
        data = self.tmp / 'data'
        shutil.rmtree(data, ignore_errors=True)
        data.write_text('不是文件夹')
        try:
            code, h, body = self.call('POST', '/api/star', {'id': '甲', 'on': True}, {'Origin': self.origin})
            self.assertEqual(code, 500)
            self.assertTrue(h['Content-Type'].startswith('application/json'))
            self.assertFalse(json.loads(body)['ok'])
        finally:
            data.unlink()

    @unittest.skipUnless(shutil.which('ffmpeg'), '需要 ffmpeg')
    def test_peaks_are_120_values_in_range(self):
        code, _, data = self.call('GET', '/api/peaks/甲')
        peaks = json.loads(data)
        self.assertEqual((code, len(peaks)), (200, 120))
        self.assertTrue(all(0 <= v <= 100 for v in peaks))


@unittest.skipUnless(Path('/usr/bin/sips').is_file(), '要用 macOS 自带的 sips')
class CoverPoolServerTest(RunningServer):
    """本机设置里写了 coverPool：每首歌的缩略图和大图都换成池里分到的那张（工单-003）。"""

    @classmethod
    def prepare(cls):
        pool = cls.tmp / '封面池'
        make_png(pool / '红.png', (200, 30, 40))
        make_png(pool / '中国' / '绿.png', (30, 160, 90))
        (cls.tmp / 'data').mkdir()
        (cls.tmp / 'data' / 'settings.json').write_text(json.dumps({'coverPool': str(pool)}), encoding='utf-8')

    def test_every_song_shows_a_different_pool_cover(self):
        songs = {s['id']: s for s in json.loads(self.call('GET', '/api/songs')[2])['songs']}
        self.assertTrue(songs['乙']['hasCover'], '乙自己没有封面，开了封面池也要有')
        big = {}
        for sid in ('甲', '乙'):
            code, h, big[sid] = self.call('GET', f'/cover/{sid}')
            self.assertEqual((code, h['Content-Type']), (200, 'image/jpeg'))
            copies = [f.read_bytes() for f in (self.tmp / 'data' / 'cover-pool').glob('*.jpg')]
            self.assertIn(big[sid], copies, f'{sid} 的大图要是池里分到的那张，不是歌曲自带的封面')
            code, _, thumb = self.call('GET', f'/thumb/{sid}')
            self.assertEqual((code, thumb[:2]), (200, b'\xff\xd8'))
        self.assertNotEqual(big['甲'], big['乙'], '池里有两张图、曲库两首歌，不该重样')

    def test_unchanged_cover_answers_304(self):
        code, h, _ = self.call('GET', '/thumb/甲')
        self.assertEqual(code, 200)
        self.assertIn('no-cache', h['Cache-Control'], '封面会换（比如开了封面池），浏览器每次都要问一句')
        code, h304, body = self.call('GET', '/thumb/甲', headers={'If-None-Match': h['ETag']})
        self.assertEqual((code, body), (304, b''))
        self.assertNotIn('Content-Length', h304, 'HTTP 规定 304 不能写「长度 0」')


    def test_deleting_a_song_gives_its_cover_back(self):
        for sid in ('甲', '乙'):                                   # 先让甲乙分好（启动后的预分可能还没跑完），丙不会抢走他们的图
            self.assertEqual(self.call('GET', f'/cover/{sid}')[0], 200)
        d = self.lib / '丙'
        d.mkdir()
        (d / 'c.m4a').write_bytes(b'3' * 1024)
        (d / '歌曲详情.json').write_text(json.dumps({'歌名': '丙', '音频文件': 'c.m4a'}, ensure_ascii=False), encoding='utf-8')
        self.assertEqual(self.call('GET', '/cover/丙')[0], 200)
        assigned = self.tmp / 'data' / 'cover-pool' / 'assigned.json'
        self.assertIn('丙', json.loads(assigned.read_text(encoding='utf-8'))['songs'])
        self.assertEqual(self.call('POST', '/api/delete', {'ids': ['丙']}, {'Origin': self.origin})[0], 200)
        self.assertNotIn('丙', json.loads(assigned.read_text(encoding='utf-8'))['songs'], '删了的歌不该再占着池里的图')


class EmptyCoverPoolServerTest(RunningServer):
    """设了封面池、但池里一张图都没有：和没设一样，没有自带封面的歌要标成没有封面，界面才画占位图而不是空白格。"""

    @classmethod
    def prepare(cls):
        pool = cls.tmp / '空的封面池'
        pool.mkdir()
        (pool / 'desktop.ini').write_text('[.ShellClassInfo]')
        (cls.tmp / 'data').mkdir()
        (cls.tmp / 'data' / 'settings.json').write_text(json.dumps({'coverPool': str(pool)}), encoding='utf-8')

    def test_falls_back_to_own_covers(self):
        songs = {s['id']: s for s in json.loads(self.call('GET', '/api/songs')[2])['songs']}
        self.assertEqual((songs['甲']['hasCover'], songs['乙']['hasCover']), (True, False))
        code, _, data = self.call('GET', '/cover/甲')
        self.assertEqual((code, data), (200, (self.lib / '甲' / '封面.jpg').read_bytes()))


class DeleteServerTest(RunningServer):
    """真删除（工单-004）：删掉曲库里这首的整个文件夹，清掉星标和缓存，记一行删除记录。每条测试自己加一首来删。"""

    def add_song(self, name, real_audio=False, cover=False):
        d = self.lib / name
        d.mkdir()
        if real_audio:
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=330:duration=2', '-c:a', 'aac', str(d / 'x.m4a')], check=True)
        else:
            (d / 'x.m4a').write_bytes(b'2' * 1024)
        info = {'歌名': name, '歌手': '歌手丙', '音频文件': 'x.m4a'} | ({'封面文件': '封面.png'} if cover else {})
        if cover:
            make_png(d / '封面.png', (90, 60, 200), 64)
        (d / '歌曲详情.json').write_text(json.dumps(info, ensure_ascii=False), encoding='utf-8')
        return d

    def delete(self, ids, headers=None):
        return self.call('POST', '/api/delete', {'ids': ids}, {'Origin': self.origin} if headers is None else headers)

    def listed(self):
        return {s['id'] for s in json.loads(self.call('GET', '/api/songs')[2])['songs']}

    def test_deletes_the_folder_and_the_star_and_records_it(self):
        d = self.add_song('要删的歌')
        self.assertIn('要删的歌', self.listed())
        self.call('POST', '/api/star', {'id': '要删的歌', 'on': True}, {'Origin': self.origin})
        code, _, body = self.delete(['要删的歌'])
        res = json.loads(body)
        self.assertEqual((code, res['ok'], res['deleted']), (200, True, ['要删的歌']))
        self.assertFalse(d.exists(), '曲库里这首的文件夹要真的没了')
        self.assertEqual(list(self.lib.glob('.删除中-要删的歌*')), [], '删干净了，不留隐藏文件夹')
        self.assertNotIn('要删的歌', self.listed())
        self.assertNotIn('要删的歌', json.loads(self.call('GET', '/api/songs')[2])['stars'])
        log = (self.tmp / 'data' / 'deleted.log').read_text(encoding='utf-8')
        self.assertIn('｜音乐｜要删的歌 - 歌手丙｜要删的歌', log)

    def test_only_the_local_page_can_delete(self):
        d = self.add_song('留着的歌')
        self.assertIn('留着的歌', self.listed())
        self.assertEqual(self.delete(['留着的歌'], headers={})[0], 403)
        self.assertEqual(self.delete(['留着的歌'], headers={'Origin': 'http://evil.example'})[0], 403)
        self.assertEqual(self.delete(['留着的歌'], headers={'Origin': self.origin, 'Host': f'evil.example:{self.port}'})[0], 403)
        self.assertTrue(d.is_dir())

    @unittest.skipIf(os.geteuid() == 0, '管理员身份不受写权限限制')
    def test_half_deleted_song_is_gone_recorded_and_explained(self):
        d = self.add_song('删不干净的歌')
        locked = d / '锁住的'
        locked.mkdir()
        (locked / 'y.wav').write_bytes(b'y')
        locked.chmod(0o500)
        self.assertIn('删不干净的歌', self.listed())
        try:
            code, _, body = self.delete(['删不干净的歌'])
            res = json.loads(body)
            self.assertEqual((code, res['ok'], res['deleted']), (200, False, ['删不干净的歌']), '已经不在曲库里，算删掉了，但要说明没删干净')
            self.assertIn('删不掉', res['error'])
            self.assertNotIn('删不干净的歌', self.listed(), '剩下的隐藏文件夹不能再当成一首歌')
            self.assertIn('｜音乐｜删不干净的歌 - 歌手丙｜删不干净的歌', (self.tmp / 'data' / 'deleted.log').read_text(encoding='utf-8'))
        finally:                                                  # 还回写权限，测试完临时曲库才删得掉
            for p in [*self.lib.glob('.删除中-*/锁住的'), locked]:
                if p.exists():
                    p.chmod(0o700)

    @unittest.skipUnless(Path('/usr/bin/sips').is_file(), '要用 macOS 自带的 sips')
    def test_thumbnail_cache_goes_with_the_song(self):
        self.add_song('有封面的歌', cover=True)
        self.assertIn('有封面的歌', self.listed())
        thumbs = self.tmp / 'data' / 'cache' / 'thumbs'
        before = {f.name for f in thumbs.glob('*.jpg')}
        self.assertEqual(self.call('GET', '/thumb/有封面的歌')[0], 200)
        made = {f.name for f in thumbs.glob('*.jpg')} - before
        self.assertEqual(len(made), 1)
        self.assertEqual(self.delete(['有封面的歌'])[0], 200)
        self.assertFalse((thumbs / made.pop()).exists(), '缩略图缓存要跟着删')

    def test_unknown_or_outside_names_delete_nothing(self):
        for bad in ('不存在', '..', '../lib', '.', ''):
            self.assertEqual(self.delete([bad])[0], 404, bad)
        self.assertTrue((self.lib / '乙').is_dir(), '曲库和里面的歌都还在')

    @unittest.skipUnless(shutil.which('ffmpeg'), '需要 ffmpeg')
    def test_waveform_cache_goes_with_the_song(self):
        self.add_song('有波形的歌', real_audio=True)
        self.assertIn('有波形的歌', self.listed())
        peaks = self.tmp / 'data' / 'cache' / 'peaks'
        before = {f.name for f in peaks.glob('*.json')}
        self.assertEqual(self.call('GET', '/api/peaks/有波形的歌')[0], 200)
        made = {f.name for f in peaks.glob('*.json')} - before
        self.assertEqual(len(made), 1)
        self.assertEqual(self.delete(['有波形的歌'])[0], 200)
        self.assertFalse((peaks / made.pop()).exists(), '波形缓存要跟着删')


class NoLibraryTest(unittest.TestCase):                             # 不能也叫 StartupTest：同名的类会把上面那个盖掉，上面的测试就不跑了
    def test_exits_with_hint_when_no_library_given(self):
        env = {k: v for k, v in os.environ.items() if k != 'HISOUND_LIBRARY'}
        r = subprocess.run([sys.executable, '-I', str(SERVER)], env=env, capture_output=True, text=True, timeout=15)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('请指定曲库目录', r.stderr)


if __name__ == '__main__':
    unittest.main()
