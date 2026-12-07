"""问答台怎么送到用户眼前：用户在不在这台电脑前、手机能不能经 Tailscale 打开。

- 在电脑前（两分钟内碰过键盘鼠标）：直接在浏览器里打开这一页。
- 不在：给 Tailscale 地址，用户在手机或别的设备上点开。Tailscale 应用没连上就替用户连上（维护者 2026-12-06 同意：
  用户在手机上时 AI 可以打开 Tailscale；只把「断开」改成「连上」，用户原有的设置一项不动）。
  只在网络里全是用户自己的设备时才对 Tailscale 开放；有别人共享进来的设备时只在本机开，因为同一网络里的设备都能打开和作答。
- Surge 这类代理软件自带的 Tailscale 只能往外连，手机连不进这台电脑，所以用的是 Tailscale 应用。
"""
import json
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE_SECONDS = 120
TAILSCALE_APP = Path('/Applications/Tailscale.app/Contents/MacOS/Tailscale')
CONNECTED_NOTE = 'Tailscale 原来没连，用户不在电脑前，已替用户连上（用完可在菜单栏的 Tailscale 里断开）'


def _run(cmd, timeout=3):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def _status(exe):
    out = _run([exe, 'status', '--json'])
    try:
        return json.loads(out) if out else {}
    except ValueError:
        return {}


def suggested_up_args(text: str):
    """`tailscale up` 嫌没把原有设置写全时，会给出一条写全了的命令；取出它的参数。只认全是 -- 开头的参数，别的一概不认。"""
    for line in (text or '').splitlines():
        try:
            words = shlex.split(line.strip())
        except ValueError:
            continue
        if words[:2] == ['tailscale', 'up'] and len(words) > 2 and all(w.startswith('--') for w in words[2:]):
            return words[2:]
    return None


def _up(exe, args):
    try:
        r = subprocess.run([exe, 'up', *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False, ''
    return r.returncode == 0, r.stdout + r.stderr


def connect(exe) -> bool:
    """把 Tailscale 从「断开」改成「连上」，原有设置照 Tailscale 自己给的写全命令带上，一项不改。"""
    ok, out = _up(exe, ['--timeout=20s'])
    if not ok and sys.platform == 'darwin' and TAILSCALE_APP.exists() and not suggested_up_args(out):
        _run(['open', '-g', '-a', str(TAILSCALE_APP.parents[2])])  # 应用没在后台运行：先把它开起来（不抢到前台）
        time.sleep(3)
        ok, out = _up(exe, ['--timeout=20s'])
    args = None if ok else suggested_up_args(out)
    if args:
        ok, out = _up(exe, args)
    return ok


def tailscale(start: bool = False):
    """返回 (地址, 名字, 说明)。能对 Tailscale 开放时地址和名字有值，说明为空或写「已替用户连上」；不能时地址为 None，说明写原因。
    start=True（用户不在电脑前）：Tailscale 没连上就替用户连上。"""
    exe = shutil.which('tailscale') or (str(TAILSCALE_APP) if TAILSCALE_APP.exists() else None)
    if not exe:
        return None, None, '这台电脑没装 Tailscale，只能在本机打开'
    st, note = _status(exe), ''
    if start and st.get('BackendState') != 'Running' and connect(exe):
        st, note = _status(exe), CONNECTED_NOTE
    if st.get('BackendState') != 'Running':
        return None, None, ('Tailscale 应用没连上' + ('，替用户连也没连成' if start else '（用户在电脑前，没替用户连）')
                            + '：要在手机上看，打开这台电脑上的 Tailscale 应用再运行一次 open')
    me = st.get('Self') or {}
    others = [p for p in (st.get('Peer') or {}).values() if p.get('UserID') != me.get('UserID')]
    if others:
        return None, None, 'Tailscale 网络里有别人的设备，为免别人看到或代答，问答台只在本机开'
    ip = next((a for a in me.get('TailscaleIPs') or [] if '.' in a), None)
    if not ip:
        return None, None, '没读到这台电脑的 Tailscale 地址，只能在本机打开'
    return ip, (me.get('DNSName') or '').rstrip('.') or None, note


def user_here() -> bool:
    """两分钟内有人碰过这台 Mac 的键盘或鼠标，就当用户在电脑前。读不到（不是 Mac）按不在算。"""
    if sys.platform != 'darwin':
        return False
    out = _run(['ioreg', '-c', 'IOHIDSystem'])
    for line in (out or '').splitlines():
        if 'HIDIdleTime' in line:
            try:
                return int(line.split('=')[-1]) / 1e9 < HERE_SECONDS
            except ValueError:
                return False
    return False


def show(url: str) -> bool:
    """在用户的默认浏览器里打开。只在用户在电脑前、AI 真的要问时调用：它会把浏览器切到最前面。"""
    return sys.platform == 'darwin' and _run(['open', url]) is not None
