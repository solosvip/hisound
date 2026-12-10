"""整理音效（规格-06、工单-025）：照整理表把音效挪进两层分类、改成规范的名字，写整理记录；能照记录撤回。

用法（python3 -I scripts/sfx/organize.py <步骤> …）：
  check <整理表文件夹> [<清单文件夹>]      查整理表：每个文件只出现一次、分类在表里、名字合规则；给了清单还查是不是一个不落
  plan  <音效库> <整理表文件夹> <计划.json>  算出每个文件挪到哪：同一小类里同名的加序号，内容完全一样的只留一个
  apply <音效库> <计划.json>                照计划挪；重复的进废纸篓；挪空的旧文件夹删掉；整理记录.csv 先写后挪
  undo  <音效库> <整理日期>                 把这一天挪过的照整理记录挪回原处（进了废纸篓的重复文件要到废纸篓里放回）

整理表：一个文件夹里的 *.jsonl，每行 {原位置, 大类, 小类, 名字, 依据, 拿不准, 备注}，原位置相对音效库。
整理记录.csv（音效库最上面，「表格」能打开）：现在的位置, 原文件名, 原来的位置, 整理日期, 来源。
"""
from __future__ import annotations

import csv
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'server'))
from sfx_standard import category_rank, in_taxonomy, name_problems  # noqa: E402

RECORD = '整理记录.csv'
FIELDS = ['现在的位置', '原文件名', '原来的位置', '整理日期', '来源']
NEEDED = ['原位置', '大类', '小类', '名字', '拿不准']


def natural_key(text: str) -> list:
    """「笑声2」排在「笑声10」前面。"""
    return [(0, int(p), '') if p.isdigit() else (1, 0, p.casefold()) for p in re.split(r'(\d+)', text) if p]


def same_key(text: str) -> str:
    """访达里算不算同一个名字：不分大小写、不分 Unicode 写法。"""
    return unicodedata.normalize('NFC', text).casefold()


def read_rows(folder: Path) -> list[dict]:
    rows = []
    for f in sorted(Path(folder).glob('*.jsonl')):
        for n, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
            if line.strip():
                try:
                    rows.append({**json.loads(line), '_来自': f'{f.name}:{n}'})
                except ValueError:
                    rows.append({'_来自': f'{f.name}:{n}', '_坏行': line})
    return rows


def check_rows(rows: list[dict], listed: list[str] | None = None) -> list[tuple[str, str]]:
    """整理表哪里不对：回 [(哪一行, 哪里不对)]，全对回 []。"""
    problems, seen = [], set()
    for r in rows:
        where = r.get('原位置') or r['_来自']
        if '_坏行' in r:
            problems.append((r['_来自'], '这一行不是 JSON'))
            continue
        if '原位置' in r:                                          # 缺别的字段的行也算「表里有」，清单对得上对不上照样查
            if r['原位置'] in seen:
                problems.append((where, '同一个文件出现了两次'))
            seen.add(r['原位置'])
        missing = [k for k in NEEDED if k not in r]
        if missing:
            problems.append((where, '少了 ' + '、'.join(missing)))
            continue
        if not in_taxonomy(r['大类'], r['小类']):
            problems.append((where, f'分类「{r["大类"]}/{r["小类"]}」不在分类表里'))
        if not isinstance(r['拿不准'], bool):
            problems.append((where, '「拿不准」要写 true 或 false'))
        problems += [(where, f'名字「{r["名字"]}」{p}') for p in name_problems(str(r['名字']), r['大类'])]
    if listed is not None:
        problems += [(p, '清单里有、整理表里没有') for p in listed if p not in seen]
        problems += [(p, '清单里没有这个文件') for p in sorted(seen - set(listed))]
    return problems


def file_hash(f: Path) -> str:
    h = hashlib.sha256()
    with open(f, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def find_duplicates(library: Path, rows: list[dict], hasher=file_hash) -> dict[str, str]:
    """内容完全一样的文件：回 {要删的原位置: 留下的原位置}。留哪个：原来所在文件夹里文件少的（分得更细），再按分类表、名字排。"""
    by_size = defaultdict(list)
    for r in rows:
        by_size[(library / r['原位置']).stat().st_size].append(r)
    folder_size = defaultdict(int)
    for r in rows:
        folder_size[str(Path(r['原位置']).parent)] += 1
    drop = {}
    for group in (g for g in by_size.values() if len(g) > 1):
        by_hash = defaultdict(list)
        for r in group:
            by_hash[hasher(library / r['原位置'])].append(r)
        for same in (s for s in by_hash.values() if len(s) > 1):
            same.sort(key=lambda r: (folder_size[str(Path(r['原位置']).parent)], category_rank(r['大类'], r['小类']), natural_key(r['原位置'])))
            drop.update({r['原位置']: same[0]['原位置'] for r in same[1:]})
    return drop


def already_there(folder: Path, name: str, moving: set[str], prefix: str) -> int:
    """小类文件夹里已经有（这次不挪的）几个叫这个名字的：「嗖」算 1，「嗖 07」算 7，取最大的；新来的接着往后编号。"""
    if not folder.is_dir():
        return 0
    pattern = re.compile(re.escape(same_key(name)) + r'(?: (\d+))?')
    most = 0
    for f in folder.iterdir():
        m = pattern.fullmatch(same_key(f.stem))
        if f.is_file() and m and same_key(prefix + f.name) not in moving:
            most = max(most, int(m.group(1) or 1))
    return most


def make_plan(library: Path, rows: list[dict], hasher=file_hash) -> dict:
    """每个文件挪到哪。同一小类里名字一样的按原文件名顺序加「 01」「 02」（超过 99 个用三位）。"""
    library = Path(library)
    drop = find_duplicates(library, rows, hasher)
    keep = [r for r in rows if r['原位置'] not in drop]
    groups = defaultdict(list)
    for r in keep:
        groups[(r['大类'], r['小类'], same_key(r['名字']))].append(r)
    moving = {same_key(r['原位置']) for r in rows}
    moves = []
    for (big, small, _), same in groups.items():
        same.sort(key=lambda r: natural_key(r['原位置']))
        taken = already_there(library / big / small, same[0]['名字'], moving, f'{big}/{small}/')
        width = 3 if len(same) + taken > 99 else 2
        for i, r in enumerate(same, taken + 1):
            name = r['名字'] if len(same) == 1 and not taken else f'{r["名字"]} {i:0{width}d}'
            to = f'{big}/{small}/{name}{Path(r["原位置"]).suffix.lower()}'
            moves.append({'from': r['原位置'], 'to': to, '拿不准': r['拿不准'], '依据': r.get('依据', ''), '备注': r.get('备注', '')})
    moves.sort(key=lambda m: (category_rank(*m['to'].split('/')[:2]), natural_key(m['to'])))
    return {'moves': moves, 'duplicates': [{'remove': k, 'same_as': v} for k, v in sorted(drop.items())]}


def plan_problems(library: Path, plan: dict) -> list[str]:
    """照计划挪会不会出事：原文件不在、两个挪到同一处、目标已经有别的文件。"""
    library, problems, targets = Path(library), [], {}
    moving = {same_key(m['from']) for m in plan['moves']}
    for m in plan['moves']:
        if not (library / m['from']).is_file():
            problems.append(f'原文件不在：{m["from"]}')
        key = same_key(m['to'])
        if key in targets:
            problems.append(f'两个文件要挪到同一处：{m["to"]}')
        targets[key] = m['from']
        if (library / m['to']).exists() and key not in moving:
            problems.append(f'目标位置已经有文件：{m["to"]}')
    return problems


def move_to_trash(f: Path) -> None:
    if shutil.which('trash'):
        subprocess.run(['trash', str(f)], check=True, capture_output=True)
    else:
        shutil.move(str(f), str(Path.home() / '.Trash' / f.name))


def read_record(library: Path) -> list[dict]:
    f = Path(library) / RECORD
    if not f.exists():
        return []
    with open(f, encoding='utf-8-sig', newline='') as fh:
        return list(csv.DictReader(fh))


def write_record(library: Path, rows: list[dict]) -> None:
    f = Path(library) / RECORD
    tmp = f.with_name('.' + f.name + '.tmp')
    with open(tmp, 'w', encoding='utf-8-sig', newline='') as fh:      # 带 BOM，「表格」和 Excel 打开中文都不乱
        w = csv.DictWriter(fh, FIELDS)
        w.writeheader()
        w.writerows({k: r.get(k, '') for k in FIELDS} for r in rows)
    os.replace(tmp, f)


def remove_empty_folders(library: Path) -> int:
    """挪空了的文件夹删掉（里面只剩 .DS_Store 也算空）；音效库本身不删。回删了几个。"""
    removed = 0
    for root, dirs, files in os.walk(library, topdown=False):
        here = Path(root)
        if here == Path(library):
            continue
        left = [f for f in os.listdir(here) if f != '.DS_Store']
        if not left:
            (here / '.DS_Store').unlink(missing_ok=True)
            here.rmdir()
            removed += 1
    return removed


def apply_plan(library: Path, plan: dict, source: str, today: str | None = None, trash=move_to_trash) -> dict:
    """照计划挪。先把这次的每一行写进整理记录（中途断了也能照记录撤回），再挪文件、把重复的放进废纸篓、删空文件夹。"""
    library = Path(library)
    problems = plan_problems(library, plan)
    if problems:
        raise ValueError('计划有问题，一个文件都没动：\n' + '\n'.join(problems[:20]))
    today = today or datetime.date.today().isoformat()
    record = read_record(library)
    record += [{'现在的位置': m['to'], '原文件名': Path(m['from']).name, '原来的位置': m['from'], '整理日期': today, '来源': source}
               for m in plan['moves'] if m['from'] != m['to']]
    write_record(library, record)
    moved = 0
    for m in plan['moves']:
        src, dst = library / m['from'], library / m['to']
        if src == dst:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.rename(src, dst)
        moved += 1
    for d in plan['duplicates']:
        trash(library / d['remove'])
    return {'moved': moved, 'trashed': len(plan['duplicates']), 'folders_removed': remove_empty_folders(library), 'date': today}


def undo(library: Path, day: str) -> dict:
    """把 day 这一天挪过的挪回原处，整理记录里删掉这些行。已经不在「现在的位置」的跳过并报出来。"""
    library = Path(library)
    record = read_record(library)
    back, missing, kept = 0, [], []
    for r in reversed(record):
        if r['整理日期'] != day:
            kept.append(r)
            continue
        src, dst = library / r['现在的位置'], library / r['原来的位置']
        if not src.is_file() or dst.exists():
            missing.append(r['现在的位置'])
            kept.append(r)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.rename(src, dst)
        back += 1
    write_record(library, list(reversed(kept)))
    return {'moved_back': back, 'skipped': missing, 'folders_removed': remove_empty_folders(library)}


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    step, args = argv[1], argv[2:]
    if step == 'check':
        rows = read_rows(Path(args[0]))
        listed = [json.loads(x)['原位置'] for f in sorted(Path(args[1]).glob('*.jsonl'))
                  for x in f.read_text(encoding='utf-8').splitlines() if x.strip()] if len(args) > 1 else None
        problems = check_rows(rows, listed)
        unsure = sum(1 for r in rows if r.get('拿不准') is True)
        print(f'{len(rows)} 行，拿不准 {unsure} 行，不合规则 {len(problems)} 处')
        for where, what in problems[:200]:
            print(f'  ✗ {where}：{what}')
        return 1 if problems else 0
    if step == 'plan':
        library, rows = Path(args[0]), read_rows(Path(args[1]))
        problems = check_rows(rows)
        if problems:
            print(f'整理表还有 {len(problems)} 处不合规则，先 check')
            return 1
        plan = make_plan(library, rows)
        Path(args[2]).write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'挪 {len(plan["moves"])} 个，重复的 {len(plan["duplicates"])} 个进废纸篓；会出事的地方：{plan_problems(library, plan) or "没有"}')
        return 0
    if step == 'apply':
        result = apply_plan(Path(args[0]), json.loads(Path(args[1]).read_text(encoding='utf-8')), source=args[2] if len(args) > 2 else '整理前的音效库')
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if step == 'undo':
        print(json.dumps(undo(Path(args[0]), args[1]), ensure_ascii=False))
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
