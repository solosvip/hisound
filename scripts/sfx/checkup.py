"""音效库体检（规格-06、工单-030）：查整个音效库合不合规范。只报告，不改文件。

用法：python3 -I scripts/sfx/checkup.py <音效库>
查这几样（前四样有一处不合就算没通过，退出码 1）：
  位置      都在「大类/小类/」两层里，大类、小类在分类表里
  名字      合起名规则（程序加在末尾的序号「 01」「 001」不算进名字）
  不该放的  视频、图片、网址、下载残留和别的不是音频的文件
  重复      内容完全一样的文件，每组列出来
  格式      不是 AAC 的 .m4a、也不是 ≤200kbps 的 MP3、AAC 的：只提醒，不算没通过
            （转了会发闷的留着原文件，见 convert.py）。码率看声音本身的，不按文件大小算（MP3 里常带一张大封面）
「待整理」里的只数个数，只查重复（新放进来的和库里已有的一样也报）；音效库最上面的「整理记录.csv」不算；隐藏的文件和文件夹不看。
查格式要 ffprobe（Homebrew 装的 ffmpeg 带着）。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'server'))
sys.path.insert(0, str(HERE))
from audio_info import AUDIO_SUFFIXES  # noqa: E402
from organize import RECORD, file_hash  # noqa: E402
from sfx_standard import INBOX, TAXONOMY, name_problems  # noqa: E402

PROBLEMS = ('位置', '名字', '不该放的', '重复')
NUMBER = re.compile(r' \d{2,3}$')                                   # 程序加的序号
KEEP_MAX_KBPS = 200                                                 # 这么小的 MP3、AAC 不重压（规格-06）
COMPRESSED = {'.mp3', '.aac'}
VIDEO = {'.mp4', '.mov', '.m4v', '.mkv', '.avi', '.webm', '.flv', '.wmv', '.mpg', '.mpeg'}
IMAGE = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.heic', '.bmp', '.tif', '.tiff'}
LINK = {'.url', '.webloc', '.html', '.htm', '.lnk'}
LEFTOVER = re.compile(r'\.(part|crdownload|download|downloading|tmp|td|!ut)$|\.baiduyun\.', re.I)
SHOWN = 50                                                          # 每一样最多列这么多条


def kind(f: Path) -> str:
    """audio、video、image、link、leftover、other。"""
    suffix = f.suffix.lower()
    if LEFTOVER.search(f.name):
        return 'leftover'
    if suffix in AUDIO_SUFFIXES:
        return 'audio'
    return 'video' if suffix in VIDEO else 'image' if suffix in IMAGE else 'link' if suffix in LINK else 'other'


WHY_NOT = {'video': '视频（用 convert.py 取出声音存成 .m4a）', 'image': '图片', 'link': '网址', 'leftover': '下载残留', 'other': '不是音频'}


def walk(library: Path) -> list[str]:
    """音效库里全部文件的相对位置（不看隐藏的）。"""
    found = []
    for root, dirs, names in os.walk(library):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.'))
        found += [str((Path(root) / n).relative_to(library)) for n in sorted(names) if not n.startswith('.')]
    return found


def place_problem(parts: tuple[str, ...]) -> str | None:
    if len(parts) == 1:
        return '直接放在音效库里，不在大类、小类里'
    if len(parts) == 2:
        return f'直接放在大类「{parts[0]}」里，没有小类'
    if len(parts) > 3:
        return '文件夹超过两层'
    if parts[0] not in TAXONOMY:
        return f'大类「{parts[0]}」不在分类表里'
    if parts[1] not in TAXONOMY[parts[0]]:
        return f'小类「{parts[1]}」不在「{parts[0]}」的分类表里'
    return None


def probe(f: Path) -> dict | None:
    """第一条声音的编码、采样率、声道数、码率（kbps，声音本身的；读不到才按文件大小算）和文件时长。没有声音回 None。"""
    try:
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,codec_name,sample_rate,channels,bit_rate'
                            ':format=duration', '-of', 'json', str(f)], capture_output=True, text=True, errors='replace')
        info = json.loads(r.stdout or '{}')
    except (OSError, ValueError):
        return None
    audio = [s for s in info.get('streams', []) if s.get('codec_type') == 'audio']
    dur = float(info.get('format', {}).get('duration') or 0)
    if not audio:
        return None
    a = audio[0]
    bits = int(a.get('bit_rate') or 0) or (f.stat().st_size * 8 / dur if dur > 0 else 0)
    return {'codec': a.get('codec_name'), 'rate': int(a.get('sample_rate') or 0), 'ch': int(a.get('channels') or 0),
            'dur': dur, 'kbps': round(bits / 1000)}


def format_note(f: Path, probe=probe) -> str | None:
    """格式提醒：.m4a 不提醒；≤200kbps 的 MP3、AAC 不提醒；别的说一句是什么。"""
    suffix = f.suffix.lower()
    if suffix == '.m4a':
        return None
    if suffix not in COMPRESSED:
        return f'{suffix[1:].upper()}，不是 AAC'
    info = probe(f)
    if not info or info['dur'] <= 0:
        return '读不出声音，可能坏了'
    return f'{suffix[1:].upper()} {info["kbps"]}kbps，超过 {KEEP_MAX_KBPS}kbps' if info['kbps'] > KEEP_MAX_KBPS else None


def duplicates(library: Path, rels: list[str], hasher=file_hash) -> list[list[str]]:
    """内容完全一样的文件：先按大小分组，大小一样的再比内容。"""
    by_size = defaultdict(list)
    for rel in rels:
        by_size[(library / rel).stat().st_size].append(rel)
    groups = []
    for same_size in (g for g in by_size.values() if len(g) > 1):
        by_hash = defaultdict(list)
        for rel in same_size:
            by_hash[hasher(library / rel)].append(rel)
        groups += [g for g in by_hash.values() if len(g) > 1]
    return sorted(groups)


def checkup(library: Path, hasher=file_hash, probe=probe) -> dict:
    """回 {位置、名字、不该放的、格式: [(相对位置, 说明)], 重复: [[相对位置…]], 文件数, 待整理}。"""
    library = Path(library)
    report = {key: [] for key in ('位置', '名字', '不该放的', '格式')}
    rels = [r for r in walk(library) if r != RECORD]
    inbox = {r for r in rels if Path(r).parts[0] == INBOX}
    for rel in (r for r in rels if r not in inbox):
        f, parts = library / rel, Path(rel).parts
        if (where := place_problem(parts)):
            report['位置'].append((rel, where))
        if (what := kind(f)) != 'audio':
            report['不该放的'].append((rel, WHY_NOT[what]))
            continue
        big = parts[0] if len(parts) > 1 else ''
        if (bad := name_problems(NUMBER.sub('', f.stem), big)):
            report['名字'].append((rel, '；'.join(bad)))
        if (note := format_note(f, probe)):
            report['格式'].append((rel, note))
    report['重复'] = duplicates(library, rels, hasher)
    return {**report, '文件数': len(rels), '待整理': len(inbox)}


def render(library: Path, report: dict) -> str:
    lines = [f'音效库体检：{library}', f'共 {report["文件数"]:,} 个文件（待整理 {report["待整理"]:,} 个）']
    for key in PROBLEMS:
        items = report[key]
        if not items:
            lines.append(f'✓ {key}：没问题')
            continue
        lines.append(f'✗ {key}：{len(items):,} 处')
        for item in items[:SHOWN]:
            lines.append('    ' + ('  =  '.join(item) if key == '重复' else f'{item[0]}：{item[1]}'))
        if len(items) > SHOWN:
            lines.append(f'    ……还有 {len(items) - SHOWN:,} 处')
    if report['格式']:
        lines.append(f'提醒 · 格式：{len(report["格式"]):,} 个不是规范格式（转了会发闷的留着原文件，只提醒）')
        lines += [f'    {rel}：{note}' for rel, note in report['格式'][:SHOWN]]
    return '\n'.join(lines)


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not Path(argv[1]).expanduser().is_dir():
        print(__doc__)
        return 2
    library = Path(argv[1]).expanduser()
    report = checkup(library)
    print(render(library, report))
    return 1 if any(report[key] for key in PROBLEMS) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
