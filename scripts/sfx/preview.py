"""整理预览（工单-025）：把整理计划画成一页网页，挪文件之前给维护者看。

用法：python3 -I scripts/sfx/preview.py <计划.json> <输出.html> <音效库> [<试听地址>]
  左边是新的分类树（大类、小类、个数），右边是这一类里每个音效的新名字和原来的位置；能搜、能只看拿不准的；
  点左边的圆钮试听：声音从开着的 hiSound 服务拿（默认 http://127.0.0.1:4391），编号按声音内容算（工单-027），
  服务还是旧版（按位置算编号）时自动换成按位置算的编号再试一次。
  最下面一组是内容完全一样、要进废纸篓的重复文件。页面不联网，数据直接写在网页里。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'server'))
from sfx_library import content_id, sfx_id  # noqa: E402  试听编号和 hiSound 服务算的一样
from sfx_standard import TAXONOMY  # noqa: E402

DUPES = '进废纸篓的重复文件'


def page_data(plan: dict, library: Path | None = None) -> dict:
    """library 给了就按声音内容算试听编号（alt 是按位置算的，旧版服务用）；没给两个都按位置算。"""
    ids = (lambda rel: content_id(Path(library) / rel)) if library else sfx_id
    items = []
    for m in plan['moves']:
        big, small, file = m['to'].split('/', 2)
        items.append({'big': big, 'small': small, 'name': file.rsplit('.', 1)[0], 'from': m['from'], 'id': ids(m['from']), 'alt': sfx_id(m['from']),
                      'unsure': bool(m.get('拿不准')), 'note': m.get('备注', '')})
    for d in plan['duplicates']:
        items.append({'big': DUPES, 'small': '', 'name': Path(d['remove']).stem, 'from': d['remove'], 'id': ids(d['remove']),
                      'alt': sfx_id(d['remove']), 'unsure': False, 'note': '和「' + d['same_as'] + '」内容完全一样，留那一个'})
    return {'order': {b: s for b, s in TAXONOMY.items()}, 'items': items}


TEMPLATE = r'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>整理后的音效库</title>
<style>
:root { --bg:#fbfaf7; --card:#fff; --low:#f2f0ea; --line:rgba(24,24,27,.08); --ink:#18181b; --ink2:#505057; --ink3:#6b6b72;
  --accent:#d4400a; --accent-bg:#f8ebe4; --sans:-apple-system,BlinkMacSystemFont,'SF Pro Text','PingFang SC','Helvetica Neue',sans-serif;
  --serif:'Songti SC','STSong',ui-serif,serif; }
* { box-sizing:border-box; margin:0; }
body { background:var(--bg); color:var(--ink); font:400 13px/20px var(--sans); height:100vh; display:flex; flex-direction:column; }
header { display:flex; align-items:center; gap:16px; padding:16px 24px; border-bottom:1px solid var(--line); }
h1 { font:700 22px/28px var(--serif); }
.stats { color:var(--ink3); font-size:12px; flex:1; }
input[type=search] { width:280px; height:32px; padding:0 12px; border-radius:8px; border:0; background:var(--low); font:inherit; outline:none; }
input[type=search]:focus { box-shadow:0 0 0 2px var(--accent-bg), 0 0 0 1px var(--accent); background:var(--card); }
label.only { display:flex; align-items:center; gap:6px; color:var(--ink2); font-weight:500; cursor:pointer; user-select:none; }
main { flex:1; display:flex; min-height:0; }
nav { width:248px; overflow:auto; padding:12px 8px 24px; border-right:1px solid var(--line); }
nav h2 { font:600 12px/16px var(--serif); color:var(--ink2); padding:16px 12px 6px; display:flex; justify-content:space-between; }
nav button { all:unset; box-sizing:border-box; width:100%; height:32px; padding:0 12px; border-radius:8px; display:flex;
  align-items:center; justify-content:space-between; cursor:pointer; color:var(--ink); font-weight:500; }
nav button:hover { background:var(--low); }
nav button.on { background:var(--accent-bg); color:var(--accent); }
nav .n { color:var(--ink3); font:500 11px/16px var(--sans); font-variant-numeric:tabular-nums; }
nav button.on .n { color:var(--accent); }
section { flex:1; overflow:auto; padding:8px 24px 48px; }
.title { font:700 18px/24px var(--serif); padding:16px 0 8px; }
.row { display:flex; align-items:center; gap:12px; height:48px; padding:0 8px; border-radius:8px; }
.row:hover { background:var(--card); box-shadow:0 1px 2px rgba(24,24,27,.05),0 4px 12px rgba(24,24,27,.06); }
.play { all:unset; flex:none; width:28px; height:28px; border-radius:50%; background:var(--low); display:grid; place-items:center; cursor:pointer; }
.play:hover, .play.on { background:var(--ink); color:#fff; }
.play svg { width:12px; height:12px; fill:currentColor; }
.text { flex:1; min-width:0; }
.name { font:600 13px/20px var(--sans); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.from { font:400 12px/16px var(--sans); color:var(--ink3); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.where { flex:none; color:var(--ink3); font-size:12px; }
.unsure { flex:none; font:600 10px/12px var(--sans); color:var(--accent); background:var(--accent-bg); padding:4px 8px; border-radius:999px; }
.empty { color:var(--ink3); padding:48px 0; text-align:center; }
</style></head><body>
<header><h1>整理后的音效库</h1><div class="stats" id="stats"></div>
<label class="only"><input type="checkbox" id="only">只看拿不准的</label><input type="search" id="q" placeholder="搜新名字或原来的位置"></header>
<main><nav id="nav"></nav><section id="list"></section></main><audio id="au"></audio>
<script>
const DATA = __DATA__, BASE = __BASE__;
const items = DATA.items, nav = document.getElementById('nav'), list = document.getElementById('list'), au = document.getElementById('au');
let view = { big: null, small: null }, playing = null;
const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const PLAY = '<svg viewBox="0 0 12 12"><path d="M3 1.5v9l7.5-4.5z"/></svg>', STOP = '<svg viewBox="0 0 12 12"><rect x="2" y="2" width="8" height="8"/></svg>';
const count = (f) => items.filter(f).length;
const bigs = [...Object.keys(DATA.order), ...new Set(items.map((i) => i.big).filter((b) => !(b in DATA.order)))];
const n = (x) => x.toLocaleString('en-US');
document.getElementById('stats').textContent = `${n(count((i) => i.big !== '__DUPES__'))} 个音效 · ${Object.keys(DATA.order).length} 个大类 · `
  + `拿不准 ${count((i) => i.unsure)} 个 · 重复要删 ${count((i) => i.big === '__DUPES__')} 个`;
function drawNav() {
  let h = `<button data-big="" class="${view.big === null ? 'on' : ''}">全部<span class="n">${count((i) => i.big !== '__DUPES__')}</span></button>`;
  for (const b of bigs) {
    const smalls = b === '__DUPES__' ? [''] : (DATA.order[b] || [...new Set(items.filter((i) => i.big === b).map((i) => i.small))]);
    h += `<h2>${esc(b)}<span class="n">${count((i) => i.big === b)}</span></h2>`;
    for (const s of smalls) {
      const n = count((i) => i.big === b && i.small === s);
      if (!n) continue;
      const on = view.big === b && view.small === s ? 'on' : '';
      h += `<button class="${on}" data-big="${esc(b)}" data-small="${esc(s)}">${esc(s || '全部')}<span class="n">${n}</span></button>`;
    }
  }
  nav.innerHTML = h;
}
function drawList() {
  const q = document.getElementById('q').value.trim().toLowerCase(), only = document.getElementById('only').checked;
  const shown = items.filter((i) => (q || only || view.big !== null ? true : i.big !== '__DUPES__')
    && (q || view.big === null || (i.big === view.big && i.small === view.small))
    && (!only || i.unsure) && (!q || (i.name + '\n' + i.from).toLowerCase().includes(q)));
  const title = q ? `搜「${esc(q)}」` : view.big === null ? '全部' : `${esc(view.big)}${view.small ? ' / ' + esc(view.small) : ''}`;
  list.innerHTML = `<div class="title">${title}（${shown.length}）</div>` + (shown.length ? shown.slice(0, 1500).map((i) => `
    <div class="row"><button class="play ${playing === i.id ? 'on' : ''}" data-id="${i.id}" title="试听">${playing === i.id ? STOP : PLAY}</button>
    <div class="text"><div class="name">${esc(i.name)}</div><div class="from" title="${esc(i.from)}">原来：${esc(i.from)}</div></div>
    ${view.big === null || q ? `<div class="where">${esc(i.big)}${i.small ? ' / ' + esc(i.small) : ''}</div>` : ''}
    ${i.unsure ? `<div class="unsure" title="${esc(i.note)}">拿不准</div>` : ''}</div>`).join('') : '<div class="empty">没有</div>')
    + (shown.length > 1500 ? `<div class="empty">还有 ${shown.length - 1500} 个没列出来：点左边一个小类，或者搜一下</div>` : '');
}
nav.addEventListener('click', (e) => {
  const b = e.target.closest('button');
  if (!b) return;
  view = b.dataset.big ? { big: b.dataset.big, small: b.dataset.small } : { big: null, small: null };
  drawNav(); drawList(); list.scrollTop = 0;
});
list.addEventListener('click', (e) => {
  const b = e.target.closest('.play');
  if (!b) return;
  if (playing === b.dataset.id) { au.pause(); playing = null; } else { au.src = BASE + '/audio/' + b.dataset.id; au.play(); playing = b.dataset.id; }
  drawList();
});
au.addEventListener('ended', () => { playing = null; drawList(); });
au.addEventListener('error', () => {                     // 服务还是按位置算编号的旧版：换按位置算的编号再试一次
  const it = items.find((i) => i.id === playing);
  if (it && !au.src.endsWith(it.alt)) { au.src = BASE + '/audio/' + it.alt; au.play(); }
});
document.getElementById('q').addEventListener('input', drawList);
document.getElementById('only').addEventListener('change', drawList);
drawNav(); drawList();
</script></body></html>
'''


def render(plan: dict, base: str = 'http://127.0.0.1:4391', library: Path | None = None) -> str:
    data = json.dumps(page_data(plan, library), ensure_ascii=False).replace('</', '<\\/')
    return TEMPLATE.replace('__DUPES__', DUPES).replace('__DATA__', data).replace('__BASE__', json.dumps(base))


if __name__ == '__main__':
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(2)
    plan = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    Path(sys.argv[2]).write_text(render(plan, *sys.argv[4:5], library=Path(sys.argv[3])), encoding='utf-8')
    print(f'写好了：{sys.argv[2]}')
