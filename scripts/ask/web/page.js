// 问答台网页：读 page.json 画题目，用户每改一处就自动存进 answers.json；AI 改了题目，两秒内这里自动刷新并标出改动。
'use strict';

const parts = location.pathname.split('/').filter(Boolean).map(decodeURIComponent);
const NAME = parts[0] === 'p' ? parts[1] : null;
const BASE = NAME ? `/p/${encodeURIComponent(NAME)}/` : '/';
const $ = (id) => document.getElementById(id);
const CHECK_SVG = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 8.5l3 3 6-7" fill="none" stroke="currentColor"'
  + ' stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';

let page = null;
let answers = { items: {}, submitted: null };
const pending = new Map();          // 题目编号 → 还没存的定时器
let confirmUntil = 0;

// ---------- 小工具 ----------
function h(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'text') node.textContent = v;
    else if (k === 'html') node.innerHTML = v;                         // 只用于本文件里写死的图标
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false) node.append(kid);
  return node;
}
const paras = (text) => String(text || '').split(/\n+/).filter((s) => s.trim()).map((s) => h('p', { text: s }));
const pad = (n) => String(n).padStart(2, '0');
const isUrl = (s) => /^https?:\/\//i.test(s || '');
const isImage = (s) => /\.(png|jpe?g|gif|webp|svg)$/i.test(s || '');
const asset = (s) => (isUrl(s) ? s : BASE + String(s).split('/').map(encodeURIComponent).join('/'));
const clock = (iso) => (iso ? iso.replace('T', ' ').slice(5, 16) : '');

async function getJSON(url) {
  const r = await fetch(url, { cache: 'no-store' });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || `读取失败（${r.status}）`);
  return r.json();
}
async function post(path, body) {
  const r = await fetch(BASE + 'api/' + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || `保存失败（${r.status}）`);
  return data;
}
let toastTimer = 0;
function toast(msg) {
  const t = $('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove('show'), 3600);
}

// ---------- 状态 ----------
const answerOf = (it) => answers.items[it.id] || {};
function stateOf(it) {
  const a = answerOf(it);
  const filled = (a.choice && a.choice.length) || a.pass === true || a.pass === false || (a.note || '').trim();
  if (!filled) {
    const sub = answers.submitted;
    return sub && sub.items && !sub.items.includes(it.id) ? 'new' : 'unanswered';
  }
  if ((a.revision || 0) < (it.revision || 1)) return 'stale';
  if (changedAfterSubmit(it)) return 'changed';
  if (it.kind === 'check') return a.pass === true ? 'pass' : 'fail';
  return 'answered';
}
/** 交给 AI 时这题已经在页上，之后答案又改了（还没存好的也算）：AI 读到的还是交的时候那份，要让用户看得出来。 */
function changedAfterSubmit(it) {
  const sub = answers.submitted, a = answerOf(it);
  return !!sub && (sub.items || []).includes(it.id) && (pending.has(it.id) || (!!a.at && a.at > sub.at));
}
const CHIP = {
  question: { unanswered: '未答', new: '新增', answered: '已答', stale: '题目改过，请再看', changed: '改过，还没交' },
  check: { unanswered: '未验', new: '新增', pass: '通过', fail: '没通过', stale: '题目改过，请再验', changed: '改过，还没交' },
};
const asked = () => page.items.filter((it) => it.kind !== 'note');
const isDone = (it) => ['answered', 'pass', 'fail', 'changed'].includes(stateOf(it));
function changedSinceSubmit() {
  const sub = answers.submitted;
  if (!sub) return true;
  if ((sub.page_revision || 0) < page.revision) return true;
  return Object.values(answers.items).some((a) => a.at && a.at > sub.at) || pending.size > 0;
}

// ---------- 顶栏 ----------
function updateChrome() {
  const items = asked();
  const done = items.filter(isDone).length;
  $('count').textContent = `已答 ${done} / ${items.length}`;
  $('progress').style.width = items.length ? `${(done / items.length) * 100}%` : '0';
  const btn = $('submit');
  const fresh = !changedSinceSubmit();
  btn.classList.toggle('primary', !fresh);
  btn.classList.toggle('done', fresh);
  btn.disabled = fresh;
  btn.textContent = fresh ? '已交给 AI' : answers.submitted ? '再次交给 AI' : '交给 AI';
  if (Date.now() < confirmUntil) btn.textContent = '仍然交出';
  for (const it of items) {
    const chip = document.querySelector(`[data-chip="${CSS.escape(it.id)}"]`);
    if (!chip) continue;
    const s = stateOf(it);
    chip.className = `chip is-${s}`;
    chip.textContent = CHIP[it.kind][s];
  }
}
function markSaved(text) {
  const s = $('saved');
  s.textContent = text;
  s.style.opacity = '1';
}

// ---------- 存答案 ----------
function setAnswer(it, patch) {
  answers.items[it.id] = { ...answerOf(it), ...patch, revision: it.revision || 1 };
  updateChrome();
  clearTimeout(pending.get(it.id));
  pending.set(it.id, setTimeout(() => save(it), 450));
  markSaved('正在保存…');
}
async function save(it) {
  pending.delete(it.id);
  const a = answerOf(it);
  const body = { id: it.id, note: a.note || '' };
  if (it.kind === 'question') body.choice = a.choice || [];
  else body.pass = a.pass === true ? true : null;
  try {
    const data = await post('answer', body);
    for (const [id, rec] of Object.entries(data.items)) if (!pending.has(id)) answers.items[id] = rec;
    answers.submitted = data.submitted;
    markSaved(`已保存 ${new Date().toLocaleTimeString('zh-CN', { hour12: false })}`);
  } catch (e) {
    markSaved('');
    toast(`没存上：${e.message}`);
  }
  updateChrome();
}
async function flush() {
  const waits = [];
  for (const [id, timer] of pending) {
    clearTimeout(timer);
    const it = page.items.find((x) => x.id === id);
    if (it) waits.push(save(it));
  }
  await Promise.all(waits);
}
async function submit() {
  const left = asked().filter((it) => !isDone(it)).length;
  if (left && Date.now() > confirmUntil) {
    confirmUntil = Date.now() + 4000;
    toast(`还有 ${left} 项没答：没答的题按「不答的话」那行处理。确定的话再点一次。`);
    updateChrome();
    setTimeout(updateChrome, 4100);
    return;
  }
  confirmUntil = 0;
  $('submit').disabled = true;
  try {
    await flush();
    answers = await post('submit', {});
    toast('已交给 AI。AI 读完会接着做；有新问题会直接更新在这一页。');
  } catch (e) {
    toast(`没交上：${e.message}`);
  }
  updateChrome();
}

// ---------- 画题目 ----------
function grow(area) {
  area.style.height = 'auto';
  area.style.height = `${area.scrollHeight + 2}px`;
}
function noteBox(it, placeholder) {
  const box = h('textarea', { class: 'note', rows: 1, placeholder, 'data-field': `${it.id}:note`, 'aria-label': placeholder });
  box.value = answerOf(it).note || '';
  box.addEventListener('input', () => {
    grow(box);
    setAnswer(it, { note: box.value });
  });
  requestAnimationFrame(() => grow(box));
  return box;
}
function thumb(src, label) {
  if (!src) return null;
  const media = isImage(src)
    ? h('img', { src: asset(src), alt: label, loading: 'lazy' })
    : h('iframe', { src: asset(src), title: label, sandbox: 'allow-scripts', tabindex: '-1' });
  // 整张缩略图是一个链接：点它在新窗口放大看。它不在选项的 label 里，所以点它不会改选这个选项（工单-002）
  const box = h('a', { class: 'thumb', href: asset(src), target: '_blank', rel: 'noopener', title: `放大看：${label}` },
    media, h('span', { class: 'thumb-open', text: '放大看 ↗' }));
  new ResizeObserver(([e]) => box.style.setProperty('--scale', e.contentRect.width / 1280)).observe(box);
  return box;
}
function head(it, i, kicker) {
  return h('div', { class: 'item-head' },
    h('div', {}, h('div', { class: 'kicker', text: `${pad(i)} · ${kicker}` }), h('h2', { text: it.title })),
    h('span', { class: 'chip', 'data-chip': it.id }));
}
function staleNote(it) {
  return stateOf(it) === 'stale' ? h('p', { class: 'stale-note', text: 'AI 在你答完以后改过这道题，你原来的答案还在，看一眼还对不对。' }) : null;
}

function renderQuestion(it, i) {
  const visual = it.options.some((o) => o.preview && !isUrl(o.preview));
  const multi = !!it.multi;
  const group = h('div', { class: `options${visual ? ' visual' : ''}`, role: multi ? 'group' : 'radiogroup', 'aria-label': it.title });
  for (const o of it.options) {
    const input = h('input', { type: multi ? 'checkbox' : 'radio', name: `q-${it.id}`, value: o.key, 'data-field': `${it.id}:${o.key}` });
    input.checked = (answerOf(it).choice || []).includes(o.key);
    const card = h('div', { class: `opt${input.checked ? ' on' : ''}` },
      visual ? thumb(o.preview, o.label) : null,
      h('label', { class: 'opt-body' }, input,
        h('div', { class: 'opt-top' }, h('span', { class: 'key', text: o.key }), h('span', { class: 'opt-label', text: o.label }),
          o.key === it.recommend ? h('span', { class: 'rec', text: '推荐' }) : null),
        o.detail ? h('p', { class: 'opt-detail', text: o.detail }) : null,
        o.pros || o.cons ? h('dl', { class: 'pc' },
          o.pros ? [h('dt', { class: 'pro', text: '优点' }), h('dd', { text: o.pros })] : null,
          o.cons ? [h('dt', { class: 'con', text: '缺点' }), h('dd', { text: o.cons })] : null) : null,
        o.preview && isUrl(o.preview) ? h('a', { class: 'open-link', href: o.preview, target: '_blank', rel: 'noopener', text: '打开看看 ↗' }) : null));
    input.addEventListener('change', () => {
      const picked = [...group.querySelectorAll('input')].filter((x) => x.checked).map((x) => x.value);
      group.querySelectorAll('.opt').forEach((c) => c.classList.toggle('on', c.querySelector('input').checked));
      setAnswer(it, { choice: picked });
    });
    group.append(card);
  }
  const rec = it.options.find((o) => o.key === it.recommend);
  return h('section', { class: 'item', 'data-id': it.id },
    head(it, i, multi ? '要你定 · 可多选' : '要你定'),
    staleNote(it),
    h('div', { class: 'scene prose' }, h('p', { class: 'label', text: '场景' }), paras(it.scene)),
    it.blocks ? h('p', { class: 'blocks', text: `卡住了：${it.blocks}` }) : null,
    group,
    h('p', { class: 'why' }, h('b', { text: `推荐 ${it.recommend}${rec ? `「${rec.label}」` : ''}：` }), it.why),
    h('p', { class: 'default', text: `不答的话：${it.default}` }),
    noteBox(it, '补充说明（选填）：想法、顾虑、别的方案都可以写'));
}

function renderCheck(it, i) {
  const a = answerOf(it);
  const btn = h('button', { class: 'pass', type: 'button', 'aria-pressed': a.pass === true ? 'true' : 'false', 'data-field': `${it.id}:pass` });
  btn.innerHTML = `${CHECK_SVG}<span>通过</span>`;
  btn.addEventListener('click', () => {
    const on = btn.getAttribute('aria-pressed') !== 'true';
    btn.setAttribute('aria-pressed', String(on));
    setAnswer(it, { pass: on ? true : null });
  });
  return h('section', { class: 'item', 'data-id': it.id },
    head(it, i, it.group ? `请你验收 · ${it.group}` : '请你验收'),
    staleNote(it),
    h('p', { class: 'label', text: '怎么做' }),
    h('ol', { class: 'steps' }, it.steps.map((s) => h('li', { text: s }))),
    h('div', { class: 'expect' }, h('p', { class: 'label', text: '应该看到' }), paras(it.expect)),
    it.preview ? h('a', { class: 'open-link', href: asset(it.preview), target: '_blank', rel: 'noopener', text: '打开要验收的地方 ↗' }) : null,
    h('div', { class: 'verdict' }, btn, noteBox(it, '没通过？写下你看到了什么')));
}

function renderNote(it) {
  return h('section', { class: 'item callout', 'data-id': it.id }, h('h2', { text: it.title }), h('div', { class: 'prose' }, paras(it.body)));
}

function renderHead() {
  const sub = answers.submitted;
  const meta = [`共 ${asked().length} 项`, `第 ${page.revision} 版`];
  if (sub) meta.push(`上次交给 AI：${clock(sub.at)}`);
  return h('div', { class: 'head' }, h('h1', { text: page.title }), h('p', { class: 'meta', text: meta.join(' · ') }),
    sub && sub.page_revision < page.revision ? h('p', { class: 'stale-note', text: 'AI 在你上次交出后更新了这一页：标「新增」「题目改过」的是要你看的。' }) : null,
    h('div', { class: 'prose' }, paras(page.intro)));
}
function renderItem(it, n) {
  return it.kind === 'note' ? renderNote(it) : it.kind === 'check' ? renderCheck(it, n) : renderQuestion(it, n);
}

// 第一次整页画；AI 改题后只换改过的题，没改的题原地不动（原型缩略图不重新加载，正在打的字也不受影响）
function render(changed) {
  const active = document.activeElement;
  const focus = active && active.dataset ? active.dataset.field : null;
  const sel = focus && 'selectionStart' in active ? [active.selectionStart, active.selectionEnd] : null;
  document.title = `${page.title} · 问答台`;
  const main = $('main');
  const headNode = renderHead();
  const old = new Map([...main.querySelectorAll(':scope > [data-id]')].map((node) => [node.dataset.id, node]));
  const oldHead = main.querySelector(':scope > .head');
  if (oldHead && changed) oldHead.replaceWith(headNode);
  else main.replaceChildren(headNode);
  let n = 0;
  let ref = headNode.nextSibling;
  for (const it of page.items) {
    const num = it.kind === 'note' ? 0 : ++n;
    let node = changed && !changed.has(it.id) ? old.get(it.id) : null;
    if (node) {
      const kicker = node.querySelector('.kicker');
      if (kicker) kicker.textContent = kicker.textContent.replace(/^\d+/, pad(num));
    } else {
      node = renderItem(it, num);
      const prev = old.get(it.id);
      if (prev && prev.isConnected) {
        if (ref === prev) ref = node;
        prev.replaceWith(node);
      }
    }
    old.delete(it.id);
    if (node === ref) ref = ref.nextSibling;
    else main.insertBefore(node, ref);
  }
  for (const node of old.values()) node.remove();
  $('barSide').hidden = false;
  updateChrome();
  const back = focus && main.querySelector(`[data-field="${CSS.escape(focus)}"]`);
  if (back && back !== active) {
    back.focus({ preventScroll: true });
    if (sel && back.setSelectionRange) back.setSelectionRange(sel[0], sel[1]);
  }
}

// ---------- 启动与自动刷新 ----------
async function poll() {
  try {
    const next = await getJSON(BASE + 'page.json');
    if (next.revision === page.revision) return;
    const before = new Map(page.items.map((it) => [it.id, it.revision]));
    const fresh = await getJSON(BASE + 'answers.json');
    for (const id of pending.keys()) fresh.items[id] = answers.items[id];     // 正在打的字以本页为准，不被刷新冲掉
    page = next;
    answers = fresh;
    const changed = page.items.filter((it) => !before.has(it.id) || before.get(it.id) !== it.revision);
    render(new Set(changed.map((it) => it.id)));
    for (const it of changed) {
      const node = document.querySelector(`[data-id="${CSS.escape(it.id)}"]`);
      if (!node) continue;
      node.classList.add('flash');
      setTimeout(() => node.classList.remove('flash'), 2400);
    }
    toast(changed.length ? `AI 更新了 ${changed.length} 处，已用黄框标出` : 'AI 更新了这一页');
  } catch (e) {
    console.error('问答台刷新失败，下一轮再试：', e);           // 服务暂时连不上时不打扰用户，但留下记录便于排查
  }
}

async function showIndex() {
  const { pages } = await getJSON('/api/pages');
  document.title = '问答台';
  $('main').replaceChildren(
    h('div', { class: 'head' }, h('h1', { text: '问答台' }), h('p', { class: 'meta', text: 'AI 要你定的事和要你验收的东西都在这里。' })),
    pages.length
      ? h('div', { class: 'pages' }, pages.map((p) => h('a', { class: 'page-card', href: `/p/${encodeURIComponent(p.name)}/` },
        h('b', { text: p.title }),
        h('span', { text: p.error ? '页面写法有问题' : `已答 ${p.done} / ${p.total} · ${p.current ? '已交给 AI' : p.submitted ? '有更新，待再交' : '等你作答'}` }))))
      : h('p', { class: 'empty', text: '现在没有要你回答的问题。' }));
}

async function start() {
  if (!NAME) return showIndex();
  try {
    [page, answers] = await Promise.all([getJSON(BASE + 'page.json'), getJSON(BASE + 'answers.json')]);
  } catch (e) {
    $('main').replaceChildren(h('p', { class: 'empty', text: `打不开这一页：${e.message}` }));
    return;
  }
  render();
  $('submit').addEventListener('click', submit);
  setInterval(poll, 2000);
  addEventListener('beforeunload', (e) => {
    if (pending.size) {
      flush();
      e.preventDefault();
    }
  });
}
start();
