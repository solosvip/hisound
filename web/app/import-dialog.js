/* 添加音乐框（工单-019、020，规格-03）：顶栏「添加音乐」或把音频文件拖进窗口时弹出（DESIGN.md 的 import-dialog）。
   拖进来、选的文件传给服务排队认；「剪映缓存」让服务把剪映里曲库还没有的歌排进去认。框里一首一行：
   认出来的打勾，没认出来的边听边填，点「加进曲库」由服务复制进曲库（原文件不动）。框关了服务照样在认，再打开接着看。
   这里只管框里的事，加进去了用 added(歌的编号们) 告诉调用方（悄悄刷新列表、说一句由调用方做）。 */
import { $, $$, esc } from './dom.js';
import { openDialog } from './dialog.js';
import { icon } from './icons.js';
import { NO_COVER } from './rows.js';
import * as player from './player.js';
import { addImported, clearImport, importAudioUrl, importCoverUrl, importFromJianying, loadImport, uploadImport } from './api.js';

const AUDIO = ['mp3', 'm4a', 'aac', 'wav', 'flac', 'ogg', 'opus', 'aiff', 'aif'];   // 和服务认得的一样
const MAX_FILE = 1024 ** 3;
const POLL_MS = 1000;
const WORKING = new Set(['uploading', 'waiting', 'identifying']);
const MUTED = new Set(['uploading', 'waiting', 'exists', 'duplicate', 'failed']);
const STATUS = { uploading: '传进来…', waiting: '排队中', identifying: '正在认…', found: '认出来了', unknown: '没认出来',
  exists: '已经有了', duplicate: '重复了', failed: '没认成', added: '加进曲库了' };

// 框关了也留着：再打开接着看，填了一半的歌名、取消的勾都还在
let jobs = [], locals = [], localCount = 0, current = null;
const picked = new Map(), typed = new Map();

const titled = (job) => Boolean(typed.get(job.id)?.title);
/** 歌名歌手是认出来的（认出来了、已加进曲库）。 */
const named = (job) => job.state === 'found' || job.state === 'added';
/** 勾得上吗：认出来的能；没认出来的填了歌名才能（规格-03）。 */
const checkable = (job) => job.state === 'found' || (job.state === 'unknown' && titled(job));
const isChecked = (job) => job.state === 'added' || (checkable(job) && (picked.get(job.id) ?? true));
const chosen = () => jobs.filter((j) => checkable(j) && isChecked(j));

function detailOf(job) {
  if (named(job)) return [job.artist || '未知歌手', job.album].filter(Boolean).join(' · ');
  if (job.state === 'exists') return `和曲库里的「${job.song}」是同一首`;
  if (job.state === 'duplicate') return job.error;
  return job.state === 'failed' ? job.error : '';
}

/** 右边一句进度：在认第几首（共几首）、认出几首；都认完了先说 note（比如剪映缓存里没有新歌），没有就说认出几首。 */
function progressText(all, note) {
  const count = (states) => all.filter((j) => states.includes(j.state)).length;
  const found = count(['found', 'added']), working = count([...WORKING]);
  if (!working) return note || (found ? `认出 ${found} 首` : '');
  return [`在认第 ${all.length - working + 1} 首，共 ${all.length} 首`, found && `认出 ${found} 首`].filter(Boolean).join(' · ');
}

function rowHtml(job) {
  const title = named(job) ? job.title : job.name;
  const box = `<label class="checkbox"><input type="checkbox" aria-label="加进曲库：${esc(title)}">${icon('check')}</label>`;
  const status = `<div class="import-item-status">${STATUS[job.state]}</div>`;
  if (job.state === 'unknown') {
    const stem = job.name.replace(/\.[^.]+$/, '');                    // 剪映缓存的文件名是一串编号，写出来没用
    const file = /^[0-9a-f]{16,}$/i.test(stem) ? '' : `<small class="import-item-file" title="${esc(job.name)}">${esc(job.name)}</small>`;
    const input = (name, label) => `<label class="text-field"><input type="text" name="${name}" placeholder="${label}" aria-label="${label}"
      maxlength="200" spellcheck="false" autocomplete="off"></label>`;
    return `${box}<button class="cover" data-act="listen" aria-label="试听「${esc(job.name)}」">${icon('play', true)}
      <span class="cover-eq"><i></i><i></i><i></i></span></button>
      <div class="import-item-fields">${input('title', '歌名')}${input('artist', '歌手')}</div>
      <div class="import-item-status">${STATUS.unknown}${file}</div>`;
  }
  const cover = job.hasCover ? `<img src="${importCoverUrl(job.id)}" alt="">` : NO_COVER;
  const detail = detailOf(job);
  return `${box}<span class="cover">${cover}</span><div class="import-item-text">
    <div class="import-item-title" title="${esc(title)}">${esc(title)}</div>
    <div class="import-item-detail" title="${esc(detail)}">${esc(detail)}</div></div>${status}`;
}

const DROP_FIRST = '把音频文件拖到这里，或点击选择', DROP_MORE = '继续拖进来，或点击选择';
const COPY_NOTE = '加进去是复制一份，原文件不动';
const QQ_HINT = '没认出来的歌：打开 QQ 音乐的「听歌识曲」，再点那一行的播放键让它听；认出来以后把歌名填上，就能加进曲库';

/* 头：一行等宽小字、宋体大标题、右上角关框；身子：落点（整块能点、下面一条找新歌的来源）、QQ 音乐的提示、列表、出错条；
   脚：左边一句说明或「清空列表」和进度，右边「加进曲库」。 */
const cardHtml = () => `<header class="dialog-head"><div class="dialog-eyebrow">IMPORT · 导入</div>
    <div class="dialog-title" id="import-title">添加音乐</div>
    <button class="icon-button" data-act="close" aria-label="关闭">${icon('x')}</button></header>
  <div class="import-body">
    <div class="import-drop-zone">
      <button class="import-drop-main" data-act="pick"><span class="import-drop-icon">${icon('upload')}</span>
        <span class="import-drop-title">${DROP_FIRST}</span>
        <span class="import-drop-hint">支持 ${AUDIO.slice(0, 6).join(' / ')} 等 · 单个最多 1 GB</span></button>
      <div class="import-sources">${icon('finder')}<span>从这里找新歌</span><button class="chip" data-act="jianying">剪映缓存</button></div>
    </div>
    <div class="import-hint" hidden>${icon('ear')}<span>${QQ_HINT}</span></div>
    <div class="import-list" hidden></div>
    <div class="error-message" role="alert" hidden><span></span></div>
  </div>
  <footer class="dialog-actions"><button class="button-ghost" data-act="clear" hidden>清空列表</button>
    <span class="import-progress" aria-live="polite"></span>
    <button class="button-primary" data-act="add" disabled>加进曲库</button></footer>
  <input type="file" multiple accept="audio/*,${AUDIO.map((a) => `.${a}`).join(',')}" hidden>`;

/** 打开添加音乐框（已经开着就用开着的）。added(歌的编号们)：加进曲库以后调；volume()：试听的音量。
    回 { addFiles(文件们) }：拖进窗口的文件交给它。 */
export function openImport({ added, volume }) {
  if (current) return current;
  let busy = false, timer = 0, note = '', listening = null, latestAsk = 0;
  const rows = new Map();
  const audio = new Audio();
  const { card, close } = openDialog({
    cls: 'import-dialog', labelledby: 'import-title', html: cardHtml(),
    holds: () => busy,
    onClose() {
      clearTimeout(timer);
      audio.pause();
      current = null;
    },
    onKey(e) {
      if (e.key !== 'Enter' || e.target.tagName !== 'INPUT' || e.target.type !== 'text' || e.isComposing) return false;
      e.preventDefault();
      add();
      return true;
    },
  });
  const list = $('.import-list', card), error = $('.error-message', card), addButton = $('[data-act="add"]', card);
  const fileInput = $('input[type="file"]', card);

  function showError(message, row) {
    $$('.text-field', list).forEach((f) => f.classList.remove('is-error'));
    $('span', error).textContent = message;
    error.hidden = !message;
    const field = row && $('[name="title"]', row);
    if (field) {
      field.closest('.text-field').classList.add('is-error');
      field.focus();
    }
  }

  function paint() {
    if (current !== api) return;
    const all = [...jobs, ...locals];
    const ids = new Set(all.map((j) => j.id));
    rows.forEach((r, id) => {
      if (!ids.has(id)) {
        r.el.remove();
        rows.delete(id);
      }
    });
    let prev = null;                                       // 上一行：每一行要紧跟在它后面（参照的是在页面上的行，不是刚换掉的旧行）
    all.forEach((job) => {
      const key = [job.state, job.title, job.artist, job.album, job.error, job.hasCover, job.song].join('|');
      let r = rows.get(job.id);
      if (!r || r.key !== key) {
        const el = document.createElement('div');
        el.dataset.id = job.id;
        el.innerHTML = rowHtml(job);
        if (job.state === 'unknown') ['title', 'artist'].forEach((k) => { $(`[name="${k}"]`, el).value = typed.get(job.id)?.[k] || ''; });
        if (!named(job)) el.title = `原文件：${job.name}`;
        if (r) r.el.replaceWith(el);
        r = { el, key };
        rows.set(job.id, r);
      }
      r.el.className = `import-item${MUTED.has(job.state) ? ' is-muted' : ''}${job.state === 'failed' ? ' is-failed' : ''}`
        + `${WORKING.has(job.state) ? ' is-working' : ''}${listening === job.id ? ' is-playing' : ''}`;
      const box = $('.checkbox input', r.el);
      box.checked = isChecked(job);
      box.disabled = busy || !checkable(job);
      const want = prev ? prev.nextElementSibling : list.firstElementChild;
      if (r.el !== want) list.insertBefore(r.el, want);
      prev = r.el;
    });
    const some = all.length > 0;
    $('.import-drop-zone', card).classList.toggle('is-compact', some);   // 有歌以后落点收成一条，把地方让给列表
    $('.import-drop-title', card).textContent = some ? DROP_MORE : DROP_FIRST;
    $('.import-hint', card).hidden = !all.some((j) => j.state === 'unknown');
    list.hidden = !some;
    $('[data-act="clear"]', card).hidden = !some;
    $('.import-progress', card).textContent = progressText(all, note) || (some ? '' : COPY_NOTE);   // 脚上只说一句
    const n = chosen().length;
    if (!busy) addButton.textContent = n ? `加进曲库（${n} 首）` : '加进曲库';
    addButton.disabled = busy || !n;
    clearTimeout(timer);
    if (all.some((j) => WORKING.has(j.state))) timer = setTimeout(refresh, POLL_MS);   // 传到一半关了框再打开，也接着看
  }

  /** 换上服务回的这一批。latestAsk 让晚到的旧回答（比如传文件之前发出去的那次刷新）不盖掉新的。 */
  function showJobs(fresh) {
    latestAsk += 1;
    jobs = fresh;
  }

  async function refresh() {
    const mine = ++latestAsk;
    try {
      const fresh = await loadImport();
      if (mine === latestAsk) jobs = fresh;
    } catch (e) {
      showError(e.message);
    }
    paint();
  }

  /** 拖进来、选好的文件：不是音频、太大的当场说；其余一个一个传给服务（传的时候先占一行）。 */
  async function addFiles(files) {
    const isAudio = (f) => AUDIO.includes(f.name.split('.').pop().toLowerCase());
    const wrong = files.filter((f) => !isAudio(f)), big = files.filter((f) => isAudio(f) && f.size > MAX_FILE);
    const names = (list) => list.map((f) => `「${f.name}」`).join('');
    showError([wrong.length && `${names(wrong)}不是音频文件`, big.length && `${names(big)}太大了（最多 1 GB）`].filter(Boolean).join('；'));
    note = '';
    const todo = files.filter((f) => isAudio(f) && f.size <= MAX_FILE).map((file) => {
      localCount += 1;
      const job = { id: `local-${localCount}`, name: file.name, state: 'uploading', title: '', artist: '', album: '', error: '', hasCover: false };
      locals.push(job);
      return [file, job];
    });
    paint();
    for (const [file, job] of todo) {
      try {
        const got = await uploadImport(file);
        locals = locals.filter((j) => j !== job);
        showJobs(jobs.some((j) => j.id === got.id) ? jobs : [...jobs, got]);
      } catch (e) {
        Object.assign(job, { state: 'failed', error: e.message });
      }
      paint();
    }
  }

  async function findJianying(button) {
    if (busy) return;
    button.disabled = true;
    note = '正在剪映缓存里找新歌…';                          // 要把缓存里每个文件都比一遍，可能要等几秒
    showError('');
    paint();
    try {
      const res = await importFromJianying();
      showJobs(res.jobs);
      note = res.found ? '' : '剪映缓存里没有曲库还没有的歌';
    } catch (e) {
      note = '';
      showError(e.message);
    }
    button.disabled = false;
    paint();
    button.focus();
  }

  async function add() {
    const items = chosen();
    if (busy || !items.length) return;
    busy = true;
    addButton.classList.add('is-loading');
    addButton.textContent = '加进曲库中…';
    $$('button, input', card).forEach((el) => { el.disabled = true; });
    showError('');
    let done = false;
    try {
      const res = await addImported(items.map((j) => ({ id: j.id, ...(j.state === 'unknown' ? typed.get(j.id) : {}) })));
      showJobs(res.jobs);
      if (res.added.length) added(res.added);
      done = !Object.keys(res.notes).length;
      if (!done) showError(res.error);
    } catch (e) {
      showError(e.message);
      showJobs(await loadImport().catch(() => jobs));
    }
    busy = false;
    addButton.classList.remove('is-loading');
    $$('button, input', card).forEach((el) => { el.disabled = false; });
    if (done) return close(true);
    paint();
  }

  async function clear() {
    if (busy) return;
    listen(null);
    try {
      showJobs(await clearImport());
    } catch (e) {
      return showError(e.message);
    }
    locals = locals.filter((j) => j.state === 'uploading');
    picked.clear();
    typed.clear();
    note = '';
    showError('');
    paint();
  }

  /** 试听没认出来的那首；再点同一首停。 */
  function listen(id) {
    audio.pause();
    listening = listening === id ? null : id;
    if (listening) {
      player.stop();
      audio.src = importAudioUrl(listening);
      audio.volume = volume();
      audio.play().catch(() => { listening = null; paint(); });
    }
    paint();
  }
  audio.addEventListener('ended', () => {
    listening = null;
    paint();
  });

  card.addEventListener('click', (e) => {
    const act = e.target.closest('[data-act]')?.dataset.act;
    if (act === 'pick') fileInput.click();
    if (act === 'jianying') findJianying(e.target.closest('button'));
    if (act === 'add') add();
    if (act === 'clear') clear();
    if (act === 'close') close(false);
    if (act === 'listen') listen(e.target.closest('[data-id]').dataset.id);
  });
  fileInput.addEventListener('change', () => {
    addFiles([...fileInput.files]);
    fileInput.value = '';
  });
  list.addEventListener('change', (e) => {
    const id = e.target.closest('[data-id]')?.dataset.id;
    if (e.target.type === 'checkbox' && id) picked.set(id, e.target.checked);
    paint();
  });
  list.addEventListener('input', (e) => {
    const row = e.target.closest('[data-id]');
    if (!row || e.target.type !== 'text') return;
    const fields = { title: $('[name="title"]', row).value.trim(), artist: $('[name="artist"]', row).value.trim() };
    typed.set(row.dataset.id, fields);
    if (e.target.name === 'title') picked.delete(row.dataset.id);   // 填了歌名自动打勾；删空了勾不上
    e.target.closest('.text-field').classList.remove('is-error');
    paint();
  });

  const api = { addFiles };
  current = api;
  paint();
  refresh();
  return api;
}
