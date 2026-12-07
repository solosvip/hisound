"""问答台的本机网页服务：只监听 127.0.0.1，把交换区里的问答页面给浏览器看，并把用户填的答案存回去。

地址：
  /                       所有问答页面的目录
  /p/<页名>/              一页问答（网页外壳是 web/ 下的三个文件，数据从下面两个地址取）
  /p/<页名>/page.json     题目；/p/<页名>/answers.json 答案
  /p/<页名>/<文件>        这一页文件夹里的原型网页、截图
  POST /p/<页名>/api/answer、/api/submit   存一题答案、交给 AI
默认只监听 127.0.0.1；用户的 Tailscale 网络里全是自己的设备时，另在 Tailscale 地址上开一份，手机也能打开（见 reach.py）。
写请求核对 Host 和 Origin，防止别的网站借用户的浏览器乱写；24 小时没人访问就自己退出，不常驻。
"""
import json
import mimetypes
import socketserver
import threading
import time
import traceback
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

import store

WEB = Path(__file__).resolve().parent / 'web'
IDLE_EXIT = 24 * 3600
STATIC = {'page.css': 'text/css; charset=utf-8', 'page.js': 'text/javascript; charset=utf-8'}


class Handler(BaseHTTPRequestHandler):
    server_version = 'ask'

    def log_message(self, *_):                                     # 不往终端刷访问记录
        pass

    def _send(self, code, body=b'', ctype='application/json; charset=utf-8'):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def _json(self, code, data):
        self._send(code, json.dumps(data, ensure_ascii=False).encode())

    def _host_ok(self):
        port = self.server.server_address[1]
        return self.headers.get('Host') in {f'{h}:{port}' for h in self.server.shared.allowed}

    def _origin_ok(self):
        port = self.server.server_address[1]
        return self.headers.get('Origin') in {f'http://{h}:{port}' for h in self.server.shared.allowed}

    def _guard(self, handle):
        self.server.shared.last_seen = time.time()
        if not self._host_ok():
            return self._send(403, b'{"error":"host"}')
        try:
            handle()
        except store.PageError as e:
            self._json(400, {'error': str(e)})
        except ValueError:
            self._json(400, {'error': '请求内容不是合法的 JSON'})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:                                          # 没预料到的错：记进服务日志、回 500，不让连接一声不响地断掉
            traceback.print_exc()
            self._json(500, {'error': '问答台出错了，详情见交换区问答台文件夹里的 .server.log'})

    def do_GET(self):
        self._guard(self._get)

    do_HEAD = do_GET

    def do_POST(self):
        self._guard(self._post)

    def _get(self):
        parts = [unquote(p) for p in urlsplit(self.path).path.split('/') if p]
        if not parts:
            return self._shell()
        if parts == ['api', 'pages']:
            return self._json(200, {'pages': [_card(n) for n in store.list_pages()]})
        if parts == ['__ask__']:
            return self._json(200, {'root': str(store.ROOT), 'binds': self.server.shared.binds})
        if len(parts) == 2 and parts[0] == 'web' and parts[1] in STATIC:
            return self._send(200, (WEB / parts[1]).read_bytes(), STATIC[parts[1]])
        if parts[0] != 'p' or len(parts) < 2:
            return self._send(404, b'{"error":"not found"}')
        folder = store.page_dir(parts[1])
        if len(parts) == 2:
            if not (folder / 'page.json').is_file():
                return self._send(404, b'{"error":"no page"}')
            return self._shell()
        if parts[2:] == ['answers.json']:
            return self._json(200, store.read_answers(parts[1]))
        target = (folder / '/'.join(parts[2:])).resolve()
        if folder.resolve() not in target.parents or not target.is_file() or target.name.endswith('.tmp') or target.name.startswith('.'):
            return self._send(404, b'{"error":"not found"}')       # 只给这一页文件夹里的文件，挡住 ../ 之类往外走
        ctype = mimetypes.guess_type(target.name)[0] or 'application/octet-stream'
        if ctype.startswith('text/') or ctype == 'application/json':
            ctype += '; charset=utf-8'
        self._send(200, target.read_bytes(), ctype)

    def _shell(self):
        self._send(200, (WEB / 'page.html').read_bytes(), 'text/html; charset=utf-8')

    def _post(self):
        if not self._origin_ok():
            return self._send(403, b'{"error":"origin"}')
        parts = [unquote(p) for p in urlsplit(self.path).path.split('/') if p]
        size = int(self.headers.get('Content-Length') or 0)
        if size > 64 * 1024 or len(parts) != 4 or parts[0] != 'p' or parts[2] != 'api':
            return self._send(400, b'{"error":"bad request"}')
        body = json.loads(self.rfile.read(size) or b'{}')
        if parts[3] == 'answer':
            data = store.save_answer(parts[1], body)
        elif parts[3] == 'submit':
            data = store.submit(parts[1])
        else:
            return self._send(404, b'{"error":"not found"}')
        self._json(200, data)


def _card(name):
    try:
        page, ans = store.read_page(name), store.read_answers(name)
    except store.PageError as e:
        return {'name': name, 'title': name, 'error': str(e)}
    st = store.status(page, ans)
    return {'name': name, 'title': page.get('title', name), 'done': st['done'], 'total': st['total'],
            'submitted': bool(ans.get('submitted')), 'current': st['submitted_current']}


class LocalServer(ThreadingHTTPServer):
    """标准库的 HTTPServer 绑好端口后会反查本机地址的主机名，查完才开始监听；DNS 慢时（断网、代理接管 DNS）要卡几十秒。
    这里不反查，主机名就用地址本身。"""

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def serve(port: int, binds=(), names=()):
    """在 127.0.0.1 和 binds 里的每个地址上监听同一个端口；names 是这些地址的别名（如 Tailscale 的机器名），Host 认它们。"""
    shared = types.SimpleNamespace(last_seen=time.time(), binds=[], allowed={'127.0.0.1', 'localhost', *names})
    servers = []
    for addr in ['127.0.0.1', *binds]:
        try:
            httpd = LocalServer((addr, port), Handler)
        except OSError as e:
            if addr == '127.0.0.1':
                raise
            print(f'没能在 {addr}:{port} 上监听（{e}），只在本机开', flush=True)
            continue
        httpd.daemon_threads = True
        httpd.shared = shared
        servers.append(httpd)
        if addr != '127.0.0.1':
            shared.binds.append(addr)
            shared.allowed.add(addr)

    def idle_watch():
        while time.time() - shared.last_seen < IDLE_EXIT:
            time.sleep(60)
        for httpd in servers:
            httpd.shutdown()

    for httpd in servers[1:]:
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
    threading.Thread(target=idle_watch, daemon=True).start()
    servers[0].serve_forever()
