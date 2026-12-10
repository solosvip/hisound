"""本机设置（data/settings.json，不进仓库）：读、取一个文件夹、改一项。

  LocalSettings(文件)
  load()                  全部设置；没有文件回 {}；读不出来（不是 JSON 对象）也回 {}，并在服务日志里说一声
  folder(名字, 默认)      设置里写的文件夹（可以用 ~），没写用默认
  save(名字, 值)          改一项、别的照旧，先写临时文件再换上，写到一半断电也不会坏
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path


class LocalSettings:
    def __init__(self, file: Path):
        self.file = file

    def load(self) -> dict:
        try:
            s = json.loads(self.file.read_text(encoding='utf-8'))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            s = None
        if not isinstance(s, dict):
            print(f'本机设置 {self.file} 读不出来（要是 JSON 对象），先按没设处理', file=sys.stderr)
            return {}
        return s

    def folder(self, name: str, default: Path) -> Path:
        value = self.load().get(name)
        return Path(value).expanduser() if isinstance(value, str) and value.strip() else default

    def save(self, name: str, value) -> None:
        settings = self.load()
        settings[name] = value
        self.file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_name('.' + self.file.name + '.tmp')
        tmp.write_text(json.dumps(settings, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(tmp, self.file)
