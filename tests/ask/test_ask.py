"""问答台的回归测试：在临时文件夹里建一页问答，真的启动服务，用 HTTP 和命令行去读写。只用标准库。"""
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

ASK = Path(__file__).resolve().parents[2] / 'scripts' / 'ask'
NAME = '测试页'


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def example_page():
    page = json.loads((ASK / 'example.json').read_text(encoding='utf-8'))
    page.pop('_写法')
    return page


class ReachTest(unittest.TestCase):
    def test_reconnect_only_reuses_the_flags_tailscale_suggests(self):
        """替用户连 Tailscale 时只照它自己给的写全命令带上原有设置；命令里混了别的东西一概不认"""
        sys.path.insert(0, str(ASK))
        import reach
        text = ("Error: changing settings via 'tailscale up' requires mentioning all non-default flags.\n\n"
                '\ttailscale up --timeout=20s --accept-dns=false --accept-routes\n')
        self.assertEqual(reach.suggested_up_args(text), ['--timeout=20s', '--accept-dns=false', '--accept-routes'])
        for bad in ['tailscale up --x; rm -rf /', 'tailscale up', 'tailscale down --x', 'tailscale up --ok "two words"', '']:
            with self.subTest(text=bad):
                self.assertIsNone(reach.suggested_up_args(bad))


class StartupTest(unittest.TestCase):
    def test_startup_does_not_wait_for_reverse_dns(self):
        """标准库的 HTTPServer 绑好端口后会反查主机名，查完才开始监听；DNS 慢时问答台迟迟打不开（GitHub 的 Mac 检查机上卡过 30 秒以上）"""
        home = Path(tempfile.mkdtemp(prefix='ask-dns-'))
        port = free_port()
        slow_dns = ('import runpy, socket, sys, time\n'
                    'socket.getfqdn = lambda *a, **k: time.sleep(60)\n'
                    'socket.gethostbyaddr = lambda *a, **k: time.sleep(60)\n'
                    f'sys.argv = ["ask.py", "serve", "--port", "{port}"]\n'
                    f'runpy.run_path({str(ASK / "ask.py")!r}, run_name="__main__")\n')
        proc = subprocess.Popen([sys.executable, '-I', '-c', slow_dns], env={**os.environ, 'ASK_HOME': str(home)},
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                try:
                    socket.create_connection(('127.0.0.1', port), 0.2).close()
                    return
                except OSError:
                    time.sleep(0.1)
            self.fail('DNS 慢时问答台 10 秒内没开始监听：启动时还在反查主机名')
        finally:
            proc.kill()
            proc.wait(5)
            proc.stderr.close()
            shutil.rmtree(home, ignore_errors=True)


class AskTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = Path(tempfile.mkdtemp(prefix='ask-test-'))
        cls.folder = cls.home / NAME
        (cls.folder / '原型').mkdir(parents=True)
        (cls.folder / '原型' / '紧凑.html').write_text('<p>紧凑</p>', encoding='utf-8')
        (cls.home / '秘密.txt').write_text('不该被读到')
        cls.env = {**os.environ, 'ASK_HOME': str(cls.home)}
        cls.port = free_port()
        cls.write_page(example_page())
        cls.proc = subprocess.Popen([sys.executable, str(ASK / 'ask.py'), 'serve', '--port', str(cls.port), '--name', 'phone.example'], env=cls.env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(100):
            try:
                socket.create_connection(('127.0.0.1', cls.port), 0.2).close()
                return
            except OSError:
                time.sleep(0.1)
        cls.proc.kill()
        raise RuntimeError('问答台服务没有在 10 秒内启动：' + cls.proc.stderr.read().decode(errors='replace'))

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(5)
        cls.proc.stderr.close()
        shutil.rmtree(cls.home, ignore_errors=True)

    @classmethod
    def write_page(cls, page):
        (cls.folder / 'page.json').write_text(json.dumps(page, ensure_ascii=False), encoding='utf-8')

    def setUp(self):
        self.write_page(example_page())
        for f in ('answers.json', '.read'):
            (self.folder / f).unlink(missing_ok=True)

    def call(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        h = dict(headers or {})
        data = json.dumps(body).encode() if body is not None else None
        if data is not None:
            h.setdefault('Content-Type', 'application/json')
        c.request(method, quote(path, safe='/%?=&:.'), body=data, headers=h)
        r = c.getresponse()
        out = r.read()
        c.close()
        return r.status, out

    @property
    def origin(self):
        return {'Origin': f'http://127.0.0.1:{self.port}'}

    def answer(self, body):
        return self.call('POST', f'/p/{NAME}/api/answer', body, self.origin)

    def cli(self, *args):
        return subprocess.run([sys.executable, str(ASK / 'ask.py'), *args], env=self.env, capture_output=True, text=True, timeout=30)

    def test_example_page_passes_lint_and_missing_fields_are_reported(self):
        self.assertEqual(self.cli('lint', NAME).returncode, 0)
        page = example_page()
        del page['items'][0]['scene'], page['items'][0]['default']
        page['items'][1]['recommend'] = 'Z'
        self.write_page(page)
        r = self.cli('lint', NAME)
        self.assertEqual(r.returncode, 1)
        for word in ('scene', 'default', 'recommend'):
            self.assertIn(word, r.stdout)

    def test_page_shell_and_data_are_served(self):
        code, body = self.call('GET', f'/p/{NAME}/')
        self.assertEqual(code, 200)
        self.assertIn(b'/web/page.js', body)
        self.assertEqual(json.loads(self.call('GET', f'/p/{NAME}/page.json')[1])['revision'], 1)
        self.assertEqual(json.loads(self.call('GET', f'/p/{NAME}/answers.json')[1]), {'items': {}, 'submitted': None})
        self.assertEqual(self.call('GET', f'/p/{NAME}/原型/紧凑.html')[0], 200)

    def test_files_outside_the_page_and_hidden_files_are_not_served(self):
        (self.folder / '.read').write_text('2026-01-01T00:00:00')
        for path in (f'/p/{NAME}/../秘密.txt', f'/p/{NAME}/%2E%2E/秘密.txt', f'/p/{NAME}/.read', '/p/不存在/'):
            self.assertEqual(self.call('GET', path)[0], 404, path)

    def test_writes_need_matching_host_and_origin(self):
        body = {'id': 'sort', 'choice': ['A']}
        self.assertEqual(self.call('POST', f'/p/{NAME}/api/answer', body)[0], 403)
        self.assertEqual(self.call('POST', f'/p/{NAME}/api/answer', body, {'Origin': 'http://evil.example'})[0], 403)
        self.assertEqual(self.call('GET', '/api/pages', headers={'Host': f'evil.example:{self.port}'})[0], 403)
        self.assertFalse((self.folder / 'answers.json').exists())

    def test_tailscale_name_is_accepted_like_the_local_address(self):
        # 手机经 Tailscale 打开时，浏览器带的 Host 和 Origin 是这台电脑在 Tailscale 里的名字
        phone = f'phone.example:{self.port}'
        self.assertEqual(self.call('GET', f'/p/{NAME}/page.json', headers={'Host': phone})[0], 200)
        code, _ = self.call('POST', f'/p/{NAME}/api/answer', {'id': 'sort', 'choice': ['A']}, {'Host': phone, 'Origin': f'http://{phone}'})
        self.assertEqual(code, 200)

    def test_answers_are_checked_against_the_page(self):
        self.assertEqual(self.answer({'id': 'sort', 'choice': ['Z']})[0], 400)
        self.assertEqual(self.answer({'id': 'sort', 'choice': ['A', 'B']})[0], 400)            # 单选题不收两个答案
        self.assertEqual(self.answer({'id': '没有这题', 'choice': []})[0], 400)
        self.assertEqual(self.answer({'id': 'decided', 'note': 'x'})[0], 400)                    # 说明类不用作答
        self.assertEqual(self.answer({'id': 'scroll', 'pass': 'yes'})[0], 400)
        self.assertEqual(self.call('POST', f'/p/{NAME}/api/answer', None, {**self.origin, 'Content-Length': '0'})[0], 400)

    def test_answer_submit_and_ai_reads_once(self):
        self.assertEqual(self.answer({'id': 'sort', 'choice': ['B'], 'note': '第一行\n第二行'})[0], 200)
        self.assertEqual(self.answer({'id': 'scroll', 'pass': None, 'note': '滚到底卡了一下'})[0], 200)
        saved = json.loads((self.folder / 'answers.json').read_text(encoding='utf-8'))
        self.assertEqual(saved['items']['sort']['choice'], ['B'])
        self.assertEqual(self.cli('wait', NAME, '--timeout', '1').returncode, 3)              # 还没交给 AI
        self.assertEqual(self.call('POST', f'/p/{NAME}/api/submit', {}, self.origin)[0], 200)
        r = self.cli('wait', NAME, '--timeout', '5')
        self.assertEqual(r.returncode, 0)
        self.assertIn('选了 B（按金额从大到小）；补充：第一行 / 第二行', r.stdout)
        self.assertIn('没通过；用户写：滚到底卡了一下', r.stdout)
        self.assertIn('未答（不答按：按推荐 A 做）', r.stdout)
        self.assertEqual(self.cli('wait', NAME, '--timeout', '1').returncode, 3)              # 同一次交出不重复叫醒

    def test_ai_update_marks_old_answers_stale_and_needs_new_submit(self):
        self.answer({'id': 'sort', 'choice': ['A']})
        self.call('POST', f'/p/{NAME}/api/submit', {}, self.origin)
        self.cli('show', NAME)
        page = example_page()
        page['revision'] = 2
        page['items'][0]['revision'] = 2
        self.write_page(page)
        r = self.cli('show', NAME)
        self.assertIn('答的是改动前的旧题', r.stdout)
        self.assertIn('还没再交', r.stdout)
        self.assertEqual(self.cli('wait', NAME, '--timeout', '1').returncode, 3)
        submitted = json.loads((self.folder / 'answers.json').read_text(encoding='utf-8'))['submitted']
        self.assertEqual(submitted['items'], ['sort', 'density', 'scroll'])                    # 记下交时有哪些题，之后加的标「新增」


if __name__ == '__main__':
    unittest.main()
