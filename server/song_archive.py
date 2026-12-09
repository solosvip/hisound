"""把一首歌照原来的识别脚本放进曲库（工单-019，规格-03）：每首一个文件夹，放音频、封面、歌曲详情.json。

  details(歌名, 歌手, 认出的那首, 时长=, 原文件路径=, 原文件名=, 内容指纹=)  这首的「歌曲详情.json」（字段和顺序同原来的脚本，另加「识别方式」）
  archive(曲库, 原文件, 详情, 封面)  放进曲库，回新文件夹。先在曲库里的隐藏文件夹（STAGING 开头）放好、核对内容，
                                    再一次改名成正式的文件夹：中途出错，曲库里不会多出半首
  folder_for(曲库, 歌名, 歌手)  文件夹名：先用歌名，重了用「歌名 - 歌手」，再重加「 (2)」「 (3)」……
  safe_name(文字)   能当文件夹名、文件名的样子（和原来的识别脚本一样）
  sha256(文件)      内容指纹
放不进去抛 ArchiveError，带一句给人看的原因。原文件只读不动。
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
import unicodedata
from datetime import datetime
from pathlib import Path

INFO = '歌曲详情.json'
STAGING = '.正在添加-'                                              # 曲库里放到一半的隐藏文件夹（列曲库时不算歌）
HOW_SHAZAM = 'Shazam 声音指纹（在 hiSound 里添加）'
HOW_MANUAL = '你在 hiSound 里听过这首并填写：歌名、歌手以你填的为准'
CHUNK = 1024 * 1024


class ArchiveError(Exception):
    """放不进曲库：带一句给人看的原因。"""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(CHUNK), b''):
            h.update(block)
    return h.hexdigest()


def safe_name(value: str) -> str:
    """能当文件夹名、文件名的样子（和原来的识别脚本一样）。"""
    value = re.sub(r'[\x00-\x1f/\\:*?"<>|]', ' ', unicodedata.normalize('NFC', value)).strip(' .')
    return value.encode('utf-8')[:160].decode('utf-8', errors='ignore').strip(' .') or '未命名歌曲'


def details(title: str, artist: str, track: dict | None, *, dur: float, origin: str, name: str, sha: str) -> dict:
    """这首的「歌曲详情.json」。track 是识别服务认出的那首（见 recognizer.parse_track），没认出来（你填的）是 None。"""
    t = track or {}
    return {'歌名': title, '歌手': artist, '专辑': t.get('album', ''), '发行日期': t.get('date', ''),
            '唱片公司': t.get('label', ''), '音乐类型': t.get('genre', ''), '歌曲详情页': t.get('url', ''),
            '封面来源': t.get('cover_url', ''), **({'Shazam歌曲编号': t['key']} if track else {}),
            '音频时长秒数': round(dur, 3), '原文件路径': origin, '原文件名': name,
            '识别时间': datetime.now().astimezone().isoformat(timespec='seconds'),
            '识别依据': [t['attempt']] if t.get('attempt') else [], '识别方式': HOW_SHAZAM if track else HOW_MANUAL,
            '音频文件': '', '封面文件': '', '音频SHA256': sha}


def folder_for(lib: Path, title: str, artist: str) -> Path:
    name = safe_name(title)
    base = safe_name(f'{name} - {artist}') if artist else name
    for candidate in dict.fromkeys((name, base)):
        if not (lib / candidate).exists():
            return lib / candidate
    n = 2
    while (lib / f'{base} ({n})').exists():
        n += 1
    return lib / f'{base} ({n})'


def archive(lib: Path, src: Path, info: dict, cover: Path | None = None) -> Path:
    """把 src 复制进曲库（文件名「歌名.扩展名」），封面存成「封面.扩展名」，写好详情；回新文件夹。"""
    info = dict(info)
    try:
        with src.open('rb') as f:
            header = f.read(12)
        ext = '.m4a' if header[4:8] == b'ftyp' else (src.suffix.lower() or '.mp3')
        info['音频文件'] = safe_name(info['歌名']) + ext
        with tempfile.TemporaryDirectory(prefix=STAGING, dir=lib) as tmp:
            staging = Path(tmp) / 'song'
            staging.mkdir()
            shutil.copy2(src, staging / info['音频文件'])
            if sha256(staging / info['音频文件']) != info['音频SHA256']:
                raise ArchiveError('复制进曲库后核对不上，没加；原文件还在')
            if cover and cover.is_file():
                info['封面文件'] = '封面' + cover.suffix
                shutil.copyfile(cover, staging / info['封面文件'])
            (staging / INFO).write_text(json.dumps(info, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            final = folder_for(lib, info['歌名'], info['歌手'])
            staging.rename(final)
    except OSError as e:
        raise ArchiveError(f'写不进曲库，没加：{e.strerror or e}') from None
    return final
