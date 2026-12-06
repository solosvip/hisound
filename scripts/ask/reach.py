"""问答台怎么送到用户眼前：用户在不在这台电脑前、手机能不能经 Tailscale 打开。

- 在电脑前（两分钟内碰过键盘鼠标）：直接在浏览器里打开这一页。
- 不在：给 Tailscale 地址，用户在手机或别的设备上点开。只在 Tailscale 开着、网络里全是用户自己的设备时才对 Tailscale 开放；
  网络里有别人共享进来的设备时只在本机开，因为同一网络里的设备都能打开和作答。
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE_SECONDS = 120
TAILSCALE_APP = Path('/Applications/Tailscale.app/Contents/MacOS/Tailscale')


def _run(cmd, timeout=3):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def tailscale():
    """返回 (地址, 名字, 说明)。能对 Tailscale 开放时地址和名字有值；不能时地址为 None，说明写原因。"""
    exe = shutil.which('tailscale') or (str(TAILSCALE_APP) if TAILSCALE_APP.exists() else None)
    if not exe:
        return None, None, '这台电脑没装 Tailscale，只能在本机打开'
    out = _run([exe, 'status', '--json'])
    try:
        st = json.loads(out) if out else None
    except ValueError:
        st = None
    if not st or st.get('BackendState') != 'Running':
        return None, None, ('Tailscale 应用没开：要在手机上看，先打开这台电脑上的 Tailscale 应用（Surge 这类代理软件自带的 Tailscale 只能往外连，'
                            '手机连不进这台电脑），再运行一次 open')
    me = st.get('Self') or {}
    others = [p for p in (st.get('Peer') or {}).values() if p.get('UserID') != me.get('UserID')]
    if others:
        return None, None, 'Tailscale 网络里有别人的设备，为免别人看到或代答，问答台只在本机开'
    ip = next((a for a in me.get('TailscaleIPs') or [] if '.' in a), None)
    if not ip:
        return None, None, '没读到这台电脑的 Tailscale 地址，只能在本机打开'
    return ip, (me.get('DNSName') or '').rstrip('.') or None, ''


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
