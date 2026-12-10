"""设置框里的音效库（工单-029）：换一个音效库文件夹、在访达中显示现在的音效库。两个文件夹里的东西都不动。

  sfx_folder_action(路径, 请求内容, 音效库, 曲库, 本机设置, 写给人看的位置) → (状态码, 回给界面的)
  /api/sfx/folder         换成请求里 folder 这个文件夹：记进本机设置，马上换过去，并在后台开始读
  /api/sfx/reveal-folder  在访达中显示现在的音效库（选中这个文件夹）
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable

from local_settings import LocalSettings
from sfx_library import SfxLibrary


def sfx_folder_action(path: str, body: dict, sfx: SfxLibrary, library: Path, settings: LocalSettings,
                      shown: Callable[[Path], str]) -> tuple[int, dict]:
    if path == '/api/sfx/reveal-folder':
        if not sfx.folder.is_dir():
            return 404, {'ok': False, 'error': f'找不到音效库文件夹：{shown(sfx.folder)}'}
        r = subprocess.run(['/usr/bin/open', '-R', str(sfx.folder)], capture_output=True, timeout=15)
        return (200 if r.returncode == 0 else 500), {'ok': r.returncode == 0}
    raw = body.get('folder')
    folder = Path(raw).expanduser() if isinstance(raw, str) and raw.strip() else None
    if not folder or not folder.is_absolute() or not folder.is_dir():
        return 400, {'ok': False, 'error': '这不是一个文件夹'}
    if folder.resolve() == library.resolve():
        return 400, {'ok': False, 'error': '音效库不能和曲库是同一个文件夹'}
    settings.save('sfxLibrary', shown(folder))
    sfx.move_to(folder)
    sfx.peek(0)                                                     # 马上在后台读新的音效库
    return 200, {'ok': True, 'folder': shown(folder)}
