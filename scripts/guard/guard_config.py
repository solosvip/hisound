"""读 scripts/guard/guard.json，并回答「这个路径算不算源码 / 界面文件 / 文档、要不要查」。

行数、行宽、文档登记、提交前拷问都按这里分类，分类规则只写这一份，免得几处各认各的。
guard.json 读不了时直接报错、不退回默认值：配置坏了要让人看见，不能悄悄按另一套规则放行。
"""
from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path
from typing import List, Optional

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = Path(__file__).resolve().parent / 'guard.json'


class GuardConfig:
    def __init__(self, raw: dict):
        def value(key):
            item = raw.get(key)
            if not isinstance(item, dict) or '值' not in item:
                raise ValueError(f'guard.json 里缺少「{key}」这一项（或缺它的「值」）')
            return item['值']

        self.source_extensions = {ext.lower() for ext in value('source_extensions')}
        self.ui_extensions = {ext.lower() for ext in value('ui_extensions')}
        self.skip_paths = list(value('skip_paths'))
        self.doc_extensions = {ext.lower() for ext in value('doc_extensions')}
        self.doc_map = [re.compile(pattern) for pattern in value('doc_map')]
        self.not_doc_paths = [re.compile(pattern) for pattern in value('not_doc_paths')]
        self.line_limit = int(value('line_limit'))
        self.shrink_only_from = int(value('shrink_only_from'))
        self.line_width = int(value('line_width'))
        self.exchange_dir = str(value('exchange_dir')).strip('/')

    # ── 分类：path 一律是相对项目根、用 / 分隔的路径（git 给的就是这种） ──

    def is_skipped(self, path: str) -> bool:
        parts = path.split('/')
        if 'node_modules' in parts or parts[0] == '.git':
            return True
        if self.exchange_dir and parts[0] == self.exchange_dir:
            return True
        for entry in self.skip_paths:
            if entry.endswith('/'):
                if path.startswith(entry):
                    return True
            elif path == entry or fnmatch.fnmatchcase(path, entry):
                return True
        return False

    def is_source(self, path: str) -> bool:
        return _suffix(path) in self.source_extensions and not self.is_skipped(path)

    def is_ui(self, path: str) -> bool:
        return _suffix(path) in self.ui_extensions and not self.is_skipped(path)

    def is_doc(self, path: str) -> bool:
        """是不是要查登记的文档（扩展名像文档、不在不查的路径里、也不是程序要读的清单）"""
        if _suffix(path) not in self.doc_extensions or self.is_skipped(path):
            return False
        return not any(pattern.fullmatch(path) for pattern in self.not_doc_paths)

    def doc_registered(self, path: str) -> bool:
        return any(pattern.fullmatch(path) for pattern in self.doc_map)


def _suffix(path: str) -> str:
    name = path.rsplit('/', 1)[-1]
    dot = name.rfind('.')
    return name[dot:].lower() if dot > 0 else ''


_cache: Optional[GuardConfig] = None


def load(path: Optional[Path] = None) -> GuardConfig:
    """读配置；不传路径时读本目录的 guard.json，并在本进程里缓存"""
    global _cache
    if path is None and _cache is not None:
        return _cache
    target = path or CONFIG_PATH
    try:
        raw = json.loads(target.read_text(encoding='utf-8'))
        config = GuardConfig(raw)
    except (OSError, ValueError, TypeError, re.error) as error:
        raise RuntimeError(f'{target} 读不了或写得不对：{error}') from error
    if path is None:
        _cache = config
    return config


def from_dict(raw: dict) -> GuardConfig:
    """测试用：直接拿一份字典建配置"""
    return GuardConfig(raw)


def default_raw() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding='utf-8'))


__all__: List[str] = ['GuardConfig', 'load', 'from_dict', 'default_raw', 'ROOT', 'CONFIG_PATH']
