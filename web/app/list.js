/* 列表：把算好的歌画成行，处理行上的一切——悬停试听、点选和多选、四个按钮、点波形跳到那里、右键菜单、开始拖动；
   还有加载中的骨架、空列表、出错这几种样子。歌怎么来、按钮做什么事，由入口通过 on 里的几件事接上。
   只画眼前这几排（工单-031，算法在 list-window.js）：滚动、窗口变大小时补画，没画的行上的样子（选中、星标、在放）画出来时照样带上。 */
import { $, $$, fractionAt } from './dom.js';
import { audioUrl, thumbUrl } from './api.js';
import { hookWaves, setProgress } from './waveform.js';
import { durationLabel } from './library.js';
import { startDrag } from './drag.js';
import { emptyHtml, errorHtml, lightButton, NO_COVER, paintRow, popButton, rowHtml, SKELETON } from './rows.js';
import { measure } from './reorder.js';
import { covers, sliceFor } from './list-window.js';

const HOVER_DELAY = 80;                                    // 鼠标停这么久（毫秒）才开始放，划过去的不算

/** 改了星标的歌有没有往前挪（或者新冒出来）：按整个列表算，不按眼前画了的那几行（挪到的地方可能没画）。 */
function movedForward(ids, was, now) {
  const at = (songs, id) => songs.findIndex((s) => s.id === id);
  return ids.some((id) => {
    const a = at(was, id), b = at(now, id);
    return b >= 0 && (a < 0 || b < a);
  });
}

/** on：{ hoverOn() 悬停试听开着没有, play(id, t), stop(), leave() 鼠标离开列表, act(动作, ids), menu(ids, x, y), retry() }
    opts：画音效时换掉的几样（规格-04）——html(项, moodOf) 一行的 HTML、time(秒) 时长的字、many(个数) 拖好几个时跟着鼠标的字。 */
export function mountList(el, on, { html = rowHtml, time = durationLabel, many = (n) => `${n} 首歌` } = {}) {
  let shown = [];                                          // 现在列表里的歌（带序号）
  const sel = new Set();
  let anchor = null, hoverTimer = 0, playingId = null, stillUntil = 0;
  const drawn = new WeakMap();                             // 行 → 画它的 HTML：下次同一首的 HTML 没变，就把这一行挪过去，不重画
  let look = () => ({}), at = null, listing = false;       // look：每首的样子；at：现在画了哪一段；listing：现在列着歌（不是空、出错、骨架）
  let notice = null, queued = 0;                           // notice：列表上面那条出错说明（滚动补画时留着）
  let heard = { t: 0, dur: 0 };                            // 正在放的那首放到哪了：它滚出去再画回来时照样标上（暂停着也对）
  const rowOf = (id) => el.querySelector(`.list-item[data-id="${CSS.escape(id)}"]`);
  const paintSelection = () => $$('.list-item', el).forEach((r) => r.classList.toggle('is-selected', sel.has(r.dataset.id)));
  /** 要操作哪几首：点的这首在选中的里面就是选中的全部（按列表顺序），不然就是这一首。 */
  const targets = (id) => (sel.has(id) && sel.size > 1 ? shown.filter((s) => sel.has(s.id)).map((s) => s.id) : [id]);

  function fill(html, busy = false) {
    listing = false;
    notice = null;
    el.setAttribute('aria-busy', String(busy));
    el.innerHTML = html;
    hookWaves(el);
  }

  /** 眼前的样子：一共几首、几栏、一排多高、滚过了多高、看得见多高。藏着的时候按上次的栏数、窗口的高算，露出来再重算。 */
  function view() {
    const style = getComputedStyle(el), shownNow = el.clientWidth > 0;
    const cols = shownNow ? style.gridTemplateColumns.split(' ').filter(Boolean).length : at?.cols || 2;
    const rowH = parseFloat(style.getPropertyValue('--list-item-height')) || $(':scope > .list-item', el)?.offsetHeight || 1;
    const origin = $(':scope > .list-spacer', el)?.offsetTop ?? parseFloat(style.paddingTop);   // 第一排从哪开始（上面可能有出错说明）
    return { count: shown.length, cols, rowH, top: el.scrollTop - origin, viewH: el.clientHeight || innerHeight };
  }

  const spacer = (height) => Object.assign(document.createElement('div'), { className: 'list-spacer', ariaHidden: 'true', style: `height: ${height}px` });

  /** 画眼前这一段（上下各多画几排）。已经画过的歌把行挪过去、只改序号和按钮，不重画（封面、波形不闪）。force：歌变了，一定重画。 */
  function draw(force = false) {
    const v = view();
    if (!force && covers(at, v)) return;
    const part = sliceFor(v), items = shown.slice(part.start, part.end);
    const old = new Map($$(':scope > .list-item[data-id]', el).map((r) => [r.dataset.id, r]));
    const looks = items.map(look), htmls = items.map((s, i) => html(s, looks[i].moodOf));
    const rows = items.map((s, i) => (drawn.get(old.get(s.id)) === htmls[i] ? old.get(s.id) : null));
    const fresh = rows.flatMap((r, i) => (r ? [] : [i]));
    if (fresh.length) {
      const t = document.createElement('template');
      t.innerHTML = fresh.map((i) => htmls[i]).join('');
      [...t.content.children].forEach((r, k) => drawn.set(rows[fresh[k]] = r, htmls[fresh[k]]));
    }
    rows.forEach((r, i) => paintRow(r, { index: items[i].index, ...looks[i], selected: sel.has(items[i].id) }));
    const focused = el.contains(document.activeElement) ? document.activeElement : null;
    const top = el.scrollTop;
    const ghosts = $$(':scope > .is-ghost', el);             // 翻牌时滚出去的旧样子（web/app/reorder.js），滚完自己收走
    el.replaceChildren(...(notice ? [notice] : []), spacer(part.before), ...rows, ...(part.after ? [spacer(part.after)] : []), ...ghosts);
    el.scrollTop = top;                                      // 焦点在列表里时，Chrome 换行会让滚到底的列表往上跳一行
    at = part;
    hookWaves(el);
    if (focused?.isConnected) focused.focus({ preventScroll: true });   // 挪行会让按钮丢了焦点，键盘用的人接着在原处
    const id = playingId;
    playingId = null;
    if (id) api.paintPlayback({ id, ...heard });             // 重画后正在放的那首照样标出来，放到哪也照旧
  }

  const redraw = () => { if (listing && el.clientWidth) draw(); };   // 藏着（切到另一页）时不画，露出来时窗口大小一变就画
  el.addEventListener('scroll', () => { if (!queued) queued = requestAnimationFrame(() => { queued = 0; redraw(); }); }, { passive: true });
  new ResizeObserver(redraw).observe(el);                  // 变大小当场补画（在这一帧画出来之前），露出来的第一眼就不缺行

  function select(id, e) {
    if (e.metaKey || e.ctrlKey) {
      sel.has(id) ? sel.delete(id) : sel.add(id);
      anchor = id;
    } else if (e.shiftKey && anchor && shown.some((s) => s.id === anchor)) {
      const ids = shown.map((s) => s.id), a = ids.indexOf(anchor), b = ids.indexOf(id);
      ids.slice(Math.min(a, b), Math.max(a, b) + 1).forEach((x) => sel.add(x));
    } else {
      const only = sel.size === 1 && sel.has(id);           // 再点一下已经单独选中的那首：取消选中
      sel.clear();
      if (!only) sel.add(id);
      anchor = id;
    }
    paintSelection();
  }

  el.addEventListener('error', (e) => {                    // 封面图拿不到时换成音符（error 不冒泡，只能在捕获阶段接）
    if (e.target.matches?.('.cover img')) e.target.outerHTML = NO_COVER;
  }, true);

  el.addEventListener('mouseover', (e) => {
    const row = e.target.closest('.list-item:not(.is-skeleton)');
    if (!row || !on.hoverOn() || row.dataset.id === playingId) return;
    if (performance.now() < stillUntil) return;            // 重排时滚到鼠标底下的歌不算悬停，不开始放
    clearTimeout(hoverTimer);
    hoverTimer = setTimeout(() => on.play(row.dataset.id, 0), HOVER_DELAY);
  });
  el.addEventListener('mouseleave', () => {
    clearTimeout(hoverTimer);
    if (on.hoverOn()) on.leave();
  });

  el.addEventListener('click', (e) => {
    if (e.target.closest('[data-act="retry"]')) return on.retry();
    const row = e.target.closest('.list-item:not(.is-skeleton)');
    if (!row) return;
    const id = row.dataset.id, act = e.target.closest('[data-act]')?.dataset.act, wave = e.target.closest('.waveform, .list-item-progress');
    clearTimeout(hoverTimer);
    if (wave) return on.play(id, fractionAt(wave, e.clientX) * +row.dataset.dur);
    if (act === 'play') return on.play(id, 0);
    if (e.target.closest('.cover') && id === playingId) return on.stop();   // 正在放的那首，点封面（跳动的小条）停下
    if (act) return on.act(act, act === 'star' ? [id] : targets(id));
    select(id, e);
  });
  el.addEventListener('dblclick', (e) => {
    const row = e.target.closest('.list-item:not(.is-skeleton)');
    if (row && !e.target.closest('[data-act], .waveform, .list-item-progress')) on.play(row.dataset.id, 0);
  });
  el.addEventListener('contextmenu', (e) => {
    const row = e.target.closest('.list-item:not(.is-skeleton)');
    if (!row) return;
    e.preventDefault();
    clearTimeout(hoverTimer);
    if (!sel.has(row.dataset.id)) select(row.dataset.id, {});
    on.menu(targets(row.dataset.id), e.clientX, e.clientY);
  });
  el.addEventListener('dragstart', (e) => {
    const row = e.target.closest('.list-item');
    if (!row) return;
    clearTimeout(hoverTimer);
    const ids = targets(row.dataset.id), first = shown.find((s) => s.id === ids[0]), held = shown.find((s) => s.id === row.dataset.id);
    const label = ids.length > 1 ? many(ids.length) : first?.title || '';
    startDrag(e, ids, first?.hasCover ? thumbUrl(first) : '', label, held && { name: held.file, url: audioUrl(held.id) });
  });

  const api = {
    /** songs 是 visibleSongs 算好的（带序号）；look(歌) → { moodOf, starred, compared }。
        已经画过的歌把行挪过去、只改序号和按钮，不重画（封面、波形不闪）。moved：改了星标的歌，给了就让换了歌的格子像翻牌一样滚到新顺序。 */
    showSongs(songs, lookOf, { moved } = {}) {
      const play = moved ? measure(el) : null, was = shown;
      notice = null;                                         // 歌重画时出错说明去掉（和原来一样）；只是滚动补画时留着
      shown = songs;
      look = lookOf;
      listing = true;
      const here = new Set(songs.map((s) => s.id));
      [...sel].forEach((id) => here.has(id) || sel.delete(id));
      el.setAttribute('aria-busy', 'false');
      draw(true);
      if (play) stillUntil = performance.now() + play(moved, movedForward(moved, was, songs));
    },
    showSkeleton(rows = 24) {
      shown = [];
      fill(SKELETON.repeat(rows), true);
    },
    showEmpty(title, detail) {
      shown = [];
      fill(emptyHtml(title, detail));
    },
    showError(message) {
      shown = [];
      fill(errorHtml(message));
    },
    /** 第一次读音效库（工单-028）：和空列表一个样子，下面一条进度。再调一次只改字和进度条（进度条滑过去，不重画）。 */
    showReading(done, total) {
      shown = [];
      if (!el.querySelector(':scope > .empty-state.is-reading')) {
        fill('<div class="empty-state is-reading" role="status"><div class="empty-state-title">正在读音效库</div><div class="empty-state-detail"></div>'
          + '<div class="reading-progress"><div class="reading-progress-bar"></div></div></div>', true);
      }
      const n = (x) => x.toLocaleString('en-US');
      el.querySelector('.is-reading .empty-state-detail').textContent = `读了 ${n(done)} 个，一共 ${n(total)} 个 · 以后打开就快了`;
      el.querySelector('.is-reading .reading-progress-bar').style.width = `${total ? Math.min(100, (done / total) * 100) : 0}%`;
    },
    /** 列表照旧留着，最上面加一条出错的说明（已经有了就不重复加）。 */
    warnAbove(message) {
      if (notice?.isConnected) return;
      el.insertAdjacentHTML('afterbegin', errorHtml(message));
      notice = el.firstElementChild;
    },
    /** 正在放哪首、放到哪：那一行变朱红、封面上出跳动的小条、波形（或细进度线）走进度、时长换成已放的时间。id 为空就是没在放。 */
    paintPlayback({ id, t = 0, dur = 0 }) {
      if (playingId && playingId !== id) {
        const old = rowOf(playingId);
        old?.classList.remove('is-playing');
        if (old) $('.list-item-duration', old).textContent = time(+old.dataset.dur);
      }
      playingId = id || null;
      heard = { t, dur };
      const row = playingId && rowOf(playingId);
      if (!row) return;
      row.classList.add('is-playing');
      const frac = t / (dur || +row.dataset.dur || 1);
      setProgress($('.waveform', row), frac);
      setProgress($('.list-item-progress', row), frac);
      $('.list-item-duration', row).textContent = time(t);
    },
    /** 选中的歌（按列表顺序）。 */
    selected: () => shown.filter((s) => sel.has(s.id)).map((s) => s.id),
    clearSelection() {
      sel.clear();
      paintSelection();
    },
    /** 只改一行上的按钮亮不亮（星标、比较区），不重画整个列表。 */
    paintButton: (id, act, lit) => lightButton(rowOf(id), act, lit),
    /** 这几首的按钮弹一下（刚点亮）或缩一下（刚熄灭）。 */
    popButtons: (ids, act) => ids.forEach((id) => popButton(rowOf(id), act)),
  };
  return api;
}
