"""本机设置（data/settings.json，不进仓库）：读、取一个文件夹。

  LocalSettings(文件)
  load()                  全部设置；没有文件回 {}；读不出来（不是 JSON 对象）也回 {}，并在服务日志里说一声
  folder(名字, 默认)      设置里写的文件夹（可以用 ~），没写用默认
"""
from __future__ import annotations

import json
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
