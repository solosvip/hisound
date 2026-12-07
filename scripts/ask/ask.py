#!/usr/bin/env python3
"""问答台：AI 向用户提问、比设计方案、请用户验收，都用这个本机网页；用户填完，AI 直接读答案。

用法（在项目根目录执行）：
  python3 scripts/ask/ask.py open <页名>     检查题目写法，确保网页服务开着，打印本机和手机（Tailscale）两个地址；
                                            用户在电脑前就直接在浏览器打开（--browser no 不弹，--browser yes 总是弹）
  python3 scripts/ask/ask.py wait <页名>     等用户点「交给 AI」（交的必须是最新一版），然后打印答案
  python3 scripts/ask/ask.py show <页名>     立刻打印答案摘要（加 --json 打印原始数据）
  python3 scripts/ask/ask.py lint <页名>     只检查 page.json 写法
  python3 scripts/ask/ask.py list            列出所有页面和作答进度
  python3 scripts/ask/ask.py stop            关掉本项目的问答台服务
页面放在 项目测试文件/交换区/问答台/<页名>/（不进 git），page.json 照本目录 example.json 写。
端口在 46100–46199 里按项目文件夹算出，被别的项目占了就往后找；服务 24 小时没人访问自己退出。
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import time
import zlib
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reach  # noqa: E402
import store  # noqa: E402

PORTS = range(46100, 46200)
STATE = store.HOME / '.server.json'


def _probe(port):
    """这个端口上是不是本项目的问答台：('ours', 它监听的额外地址) / ('free', None) / ('taken', None)。"""
    try:
        with urlopen(f'http://127.0.0.1:{port}/__ask__', timeout=1) as r:
            info = json.load(r)
            return ('ours', info.get('binds') or []) if info.get('root') == str(store.ROOT) else ('taken', None)
    except ConnectionRefusedError:
        return 'free', None
    except OSError as e:
        return ('free', None) if isinstance(getattr(e, 'reason', None), ConnectionRefusedError) else ('taken', None)
    except ValueError:
        return 'taken', None


def _candidates():
    start = zlib.crc32(str(store.ROOT).encode()) % len(PORTS)
    try:
        known = json.loads(STATE.read_text())['port']
        yield known
    except (OSError, ValueError, KeyError):
        pass
    for i in range(len(PORTS)):
        yield PORTS[(start + i) % len(PORTS)]


def _start(port, binds, names):
    store.HOME.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, __file__, 'serve', '--port', str(port)]
    for b in binds:
        cmd += ['--bind', b]
    for n in names:
        cmd += ['--name', n]
    log = open(store.HOME / '.server.log', 'a')
    proc = subprocess.Popen(cmd, cwd=store.ROOT, stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
    for _ in range(50):
        if _probe(port)[0] == 'ours':
            STATE.write_text(json.dumps({'port': port, 'pid': proc.pid}))
            return True
        time.sleep(0.1)
    proc.kill()
    return False


def ensure_server(binds=(), names=()):
    """确保本项目的问答台开着，并且监听的地址和现在该开的一致（Tailscale 开关变了就重启一次）。返回端口和实际额外地址。"""
    for port in _candidates():
        state, running = _probe(port)
        if state == 'ours' and sorted(running) == sorted(binds):
            return port, running
        if state == 'ours':
            cmd_stop(quiet=True)
            time.sleep(0.3)
            state = _probe(port)[0]
        if state == 'free' and _start(port, binds, names):
            return port, _probe(port)[1] or []
    sys.exit('问答台服务没能启动：46100–46199 的端口都被占了，或者启动出错（看问答台文件夹里的 .server.log）')


def cmd_open(name, browser):
    """打印本机和手机两个地址；用户在电脑前就直接在浏览器里打开这一页。"""
    errs = store.lint(store.read_page(name))
    if errs:
        sys.exit('page.json 写法有问题，改好再打开：\n  ' + '\n  '.join(errs))
    here = reach.user_here()
    ip, host, why = reach.tailscale(start=not here)  # 用户不在电脑前：Tailscale 没连就替用户连上
    port, binds = ensure_server([ip] if ip else [], [host] if host else [])
    path = f'/p/{quote(name)}/'
    local = f'http://127.0.0.1:{port}{path}'
    print(f'本机：{local}')
    if ip and ip in binds:
        print(f'手机等其他设备（Tailscale）：http://{ip}:{port}{path}' + (f'\n{why}' if why else ''))
    else:
        print(f'手机上打不开：{why or "没能在 Tailscale 地址上开，详情见问答台文件夹里的 .server.log"}')
    if browser == 'yes' or (browser == 'auto' and here):
        print('已在浏览器里打开（用户在这台电脑前）' if reach.show(local) else '没能自动打开浏览器，请把上面的地址发给用户')
    else:
        print('用户不在这台电脑前：没有弹浏览器，把手机地址发给用户')


def _delivered(name):
    """AI 上次读到的是哪一次「交给 AI」；同一次交出不重复叫醒 AI。"""
    try:
        return (store.page_dir(name) / '.read').read_text().strip()
    except OSError:
        return ''


def _deliver(name, ans):
    print(store.summary(name))
    if ans.get('submitted'):
        (store.page_dir(name) / '.read').write_text(ans['submitted']['at'])


def cmd_wait(name, timeout):
    """等到用户把最新一版交给 AI、而且这次交出 AI 还没读过，再打印答案。适合放在后台跑，结束时 AI 会被叫醒。"""
    end = time.time() + timeout if timeout else None
    while True:
        page, ans = store.read_page(name), store.read_answers(name)
        if store.status(page, ans)['submitted_current'] and ans['submitted']['at'] != _delivered(name):
            return _deliver(name, ans)
        if end and time.time() > end:
            print(f'等了 {timeout} 秒，用户还没有新交出（页面现在是第 {page.get("revision")} 版）。')
            sys.exit(3)
        time.sleep(2)


def cmd_stop(quiet=False):
    try:
        pid = json.loads(STATE.read_text())['pid']
        os.kill(pid, signal.SIGTERM)
        STATE.unlink()
        msg = '问答台服务已关闭'
    except (OSError, ValueError, KeyError):
        msg = '问答台服务没在运行'
    if not quiet:
        print(msg)


def main():
    ap = argparse.ArgumentParser(description='问答台：网页提问、比方案、验收')
    ap.add_argument('command', choices=['open', 'wait', 'show', 'lint', 'list', 'stop', 'serve'])
    ap.add_argument('name', nargs='?')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--timeout', type=int, default=0, help='wait 最多等多少秒，0＝一直等')
    ap.add_argument('--port', type=int)
    ap.add_argument('--browser', choices=['auto', 'yes', 'no'], default='auto', help='open 时要不要弹浏览器：auto＝用户在电脑前才弹')
    ap.add_argument('--bind', action='append', default=[], help=argparse.SUPPRESS)
    ap.add_argument('--name', action='append', default=[], dest='names', help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.command in ('open', 'wait', 'show', 'lint') and not a.name:
        ap.error(f'{a.command} 要给页名')
    try:
        if a.command == 'serve':
            import server
            server.serve(a.port, a.bind, a.names)
        elif a.command == 'open':
            cmd_open(a.name, a.browser)
        elif a.command == 'wait':
            cmd_wait(a.name, a.timeout)
        elif a.command == 'show':
            page, ans = store.read_page(a.name), store.read_answers(a.name)
            if a.json:
                print(json.dumps({'page': page, 'answers': ans}, ensure_ascii=False, indent=2))
            elif store.status(page, ans)['submitted_current']:
                _deliver(a.name, ans)
            else:
                print(store.summary(a.name))
        elif a.command == 'lint':
            errs = store.lint(store.read_page(a.name))
            print('写法没问题' if not errs else '\n'.join(errs))
            sys.exit(1 if errs else 0)
        elif a.command == 'list':
            for n in store.list_pages():
                print(store.summary(n).splitlines()[0])
        else:
            cmd_stop()
    except store.PageError as e:
        sys.exit(str(e))


if __name__ == '__main__':
    main()
