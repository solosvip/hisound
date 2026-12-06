"""问答台的数据：一页问答＝交换区里的一个文件夹。

  page.json     AI 写：标题、说明、题目（提问 question / 验收 check / 说明 note）
  answers.json  网页写：每题的答案，以及用户最后一次「交给 AI」时交的是第几版
  其他文件      原型网页、截图等，题目里用相对路径引用

AI 改题目时把 page.json 的 revision 加 1，改到的题自己的 revision 也加 1；网页据此标出「已更新」「新增」，
用户已经填的答案按题目编号保留，不会因为 AI 改题而丢。只用标准库，兼容 Python 3.9。
"""
import json
import os
import re
import threading
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOME = Path(os.environ.get('ASK_HOME') or ROOT / '项目测试文件' / '交换区' / '问答台')
NAME_OK = re.compile(r'[^/\\\0]{1,80}')
KINDS = ('question', 'check', 'note')
NOTE_MAX = 5000
_lock = threading.Lock()


class PageError(ValueError):
    """page.json 写得不对；说明文字直接给 AI 看。"""


def page_dir(name: str) -> Path:
    if not NAME_OK.fullmatch(name) or name in ('.', '..') or name.startswith('.'):
        raise PageError(f'页名不合法：{name!r}')
    return HOME / name


def list_pages():
    if not HOME.is_dir():
        return []
    return sorted((p.name for p in HOME.iterdir() if (p / 'page.json').is_file()), key=lambda n: -(HOME / n / 'page.json').stat().st_mtime)


def _read_json(path: Path, empty):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return empty
    except json.JSONDecodeError as e:
        raise PageError(f'{path.name} 不是合法的 JSON：第 {e.lineno} 行 {e.msg}') from None


def _write_json(path: Path, data):
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(tmp, path)                                         # 先写临时文件再换名：网页和 AI 永远读不到写了一半的文件


def read_page(name: str) -> dict:
    page = _read_json(page_dir(name) / 'page.json', None)
    if page is None:
        raise PageError(f'没有这一页：{name}')
    return page


def read_answers(name: str) -> dict:
    data = _read_json(page_dir(name) / 'answers.json', {})
    data.setdefault('items', {})
    data.setdefault('submitted', None)
    return data


def lint(page: dict) -> list:
    """检查 page.json 的写法，返回问题清单（空＝没问题）。"""
    errs = []
    if not str(page.get('title', '')).strip():
        errs.append('缺 title（这一页的标题）')
    if not isinstance(page.get('revision'), int):
        errs.append('revision 要写整数，AI 每改一次页面加 1')
    items = page.get('items')
    if not isinstance(items, list) or not items:
        return errs + ['items 要是非空列表']
    seen = set()
    for i, it in enumerate(items, 1):
        where = f'第 {i} 题'
        iid, kind = it.get('id'), it.get('kind')
        if not iid or not isinstance(iid, str):
            errs.append(f'{where} 缺 id')
        elif iid in seen:
            errs.append(f'{where} 的 id「{iid}」重复了')
        seen.add(iid)
        if kind not in KINDS:
            errs.append(f'{where} 的 kind 只能是 question / check / note')
            continue
        if not str(it.get('title', '')).strip():
            errs.append(f'{where} 缺 title')
        if kind != 'note' and not isinstance(it.get('revision'), int):
            errs.append(f'{where} 缺 revision（整数，改到这题时加 1）')
        if kind == 'question':
            errs += _lint_question(where, it)
        elif kind == 'check':
            if not isinstance(it.get('steps'), list) or not it['steps']:
                errs.append(f'{where} 是验收项，要写 steps（操作步骤列表）')
            if not str(it.get('expect', '')).strip():
                errs.append(f'{where} 是验收项，要写 expect（期望看到什么）')
    return errs


def _lint_question(where, it):
    errs = []
    if not str(it.get('scene', '')).strip():
        errs.append(f'{where} 缺 scene：先讲这件事在用户实际使用中会怎样')
    opts = it.get('options')
    if not isinstance(opts, list) or len(opts) < 2:
        return errs + [f'{where} 至少要有两个选项']
    keys = [o.get('key') for o in opts]
    if len(set(keys)) != len(keys) or not all(keys):
        errs.append(f'{where} 的选项 key 要各不相同')
    for o in opts:
        if not str(o.get('label', '')).strip():
            errs.append(f'{where} 选项 {o.get("key")} 缺 label')
    if it.get('recommend') not in keys:
        errs.append(f'{where} 的 recommend 要是某个选项的 key')
    if not str(it.get('why', '')).strip():
        errs.append(f'{where} 缺 why（为什么推荐）')
    if not str(it.get('default', '')).strip():
        errs.append(f'{where} 缺 default（用户不答按什么处理）')
    return errs


def save_answer(name: str, body: dict) -> dict:
    """网页存一题的答案。只收 page.json 里有的题，字段按题型核对，不信任网页发来的任何其他东西。"""
    page = read_page(name)
    items = {it['id']: it for it in page.get('items', []) if isinstance(it, dict) and 'id' in it}
    it = items.get(body.get('id'))
    if not it or it.get('kind') == 'note':
        raise PageError('没有这道题')
    note = body.get('note', '')
    if not isinstance(note, str) or len(note) > NOTE_MAX:
        raise PageError('补充说明太长或格式不对')
    rec = {'note': note, 'revision': it.get('revision', 1), 'at': _now()}
    if it['kind'] == 'question':
        keys = {o.get('key') for o in it.get('options', [])}
        choice = body.get('choice', [])
        if not isinstance(choice, list) or not set(choice) <= keys or (len(choice) > 1 and not it.get('multi')):
            raise PageError('选项不对')
        rec['choice'] = choice
    else:
        if body.get('pass') not in (True, False, None):
            raise PageError('通过只能是是或否')
        rec['pass'] = body.get('pass')
    with _lock:
        data = read_answers(name)
        data['items'][it['id']] = rec
        _write_json(page_dir(name) / 'answers.json', data)
    return data


def submit(name: str) -> dict:
    page = read_page(name)
    with _lock:
        data = read_answers(name)
        asked = [it.get('id') for it in page.get('items', []) if it.get('kind') != 'note']
        data['submitted'] = {'at': _now(), 'page_revision': page.get('revision', 0), 'items': asked}   # 记下交时有哪些题，之后加的题网页标「新增」
        _write_json(page_dir(name) / 'answers.json', data)
    return data


def _now():
    return datetime.now().isoformat(timespec='seconds')


def status(page: dict, answers: dict) -> dict:
    """每题的状态，给网页和 AI 共用：unanswered 未答 / answered 已答 / stale 题改过、答案是旧版的。"""
    out, done, total = {}, 0, 0
    for it in page.get('items', []):
        if it.get('kind') == 'note':
            continue
        total += 1
        a = answers['items'].get(it['id'])
        filled = a and (a.get('choice') or a.get('pass') is not None or a.get('note', '').strip())
        if not filled:
            out[it['id']] = 'unanswered'
        elif a.get('revision', 0) < it.get('revision', 1):
            out[it['id']] = 'stale'
        else:
            out[it['id']] = 'answered'
            done += 1
    sub = answers.get('submitted')
    fresh = bool(sub) and sub.get('page_revision', -1) >= page.get('revision', 0)
    return {'items': out, 'done': done, 'total': total, 'submitted_current': fresh}


def summary(name: str) -> str:
    """给 AI 读的答案摘要：一题一行，选了什么、补充了什么、验收过没过。"""
    page, ans = read_page(name), read_answers(name)
    st, sub = status(page, ans), ans.get('submitted')
    head = f'页面：{page.get("title")}（第 {page.get("revision")} 版；已答 {st["done"]}/{st["total"]}）'
    if sub:
        head += f'\n用户 {sub["at"]} 交给 AI，交的是第 {sub["page_revision"]} 版' + ('' if st['submitted_current'] else '；之后页面又改过，用户还没再交')
    else:
        head += '\n用户还没有点「交给 AI」'
    lines = [head]
    for it in page.get('items', []):
        if it.get('kind') == 'note':
            continue
        a, s = ans['items'].get(it['id'], {}), st['items'][it['id']]
        lines.append(f'[{it["id"]}] {it.get("title")} —— {_describe(it, a, s)}')
    return '\n'.join(lines)


def _describe(it, a, s):
    if s == 'unanswered':
        return '未答' + (f'（不答按：{it.get("default")}）' if it.get('kind') == 'question' else '')
    flag = '【答的是改动前的旧题，需重看】' if s == 'stale' else ''
    note = ' / '.join(x.strip() for x in a.get('note', '').splitlines() if x.strip())   # 多行补充并成一行，AI 读起来不串题
    if it['kind'] == 'question':
        labels = {o['key']: o.get('label', '') for o in it.get('options', [])}
        pick = '、'.join(f'{k}（{labels.get(k, "")}）' for k in a.get('choice', [])) or '没选'
        return f'{flag}选了 {pick}' + (f'；补充：{note}' if note else '')
    verdict = '通过' if a.get('pass') is True else ('没通过' if note or a.get('pass') is False else '没点通过')   # 网页上只有「通过」和输入框：没点通过、写了话＝没通过
    return f'{flag}{verdict}' + (f'；用户写：{note}' if note else '')
