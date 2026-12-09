"""给出界面用的文件：web/ 下的样式、脚本、图标（新页面要用，工单-005）。

只认下面这几类文件；只在 web/ 这个文件夹里找，「..」、隐藏文件、符号链接一律不给，别的文件（比如网页本身、Python）也不给。
网页入口不从这里给，由服务按固定地址给出。
"""
from __future__ import annotations

from pathlib import Path

TYPES = {
    '.css': 'text/css; charset=utf-8',
    '.js': 'text/javascript; charset=utf-8',
    '.svg': 'image/svg+xml',
    '.png': 'image/png',
}


def find(root: Path, url_path: str) -> tuple[Path, str] | None:
    """网址里的路径（已经解码，以 / 开头）→（文件, 内容类型）；不该给或没有这个文件时给 None。"""
    parts = url_path.split('/')[1:]
    if not parts or any(p in ('', '.', '..') or p.startswith('.') or '\\' in p or '\0' in p for p in parts):
        return None
    f = root
    for p in parts:
        f = f / p
        if f.is_symlink():
            return None
    kind = TYPES.get(f.suffix.lower())
    if not kind or not f.is_file():
        return None
    return f, kind
