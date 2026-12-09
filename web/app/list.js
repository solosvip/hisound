/* 列表：把算好的歌画成行，处理行上的一切——悬停试听、点选和多选、四个按钮、点波形跳到那里、右键菜单、开始拖动；
   还有加载中的骨架、空列表、出错这几种样子。歌怎么来、按钮做什么事，由入口通过 on 里的几件事接上。 */
import { $, $$, fractionAt } from './dom.js';
import { audioUrl, thumbUrl } from './api.js';
import { hookWaves, setProgress } from './waveform.js';
import { durationLabel } from './library.js';
import { startDrag } from './drag.js';
import { buttonLabel, emptyHtml, errorHtml, NO_COVER, rowHtml, SKELETON } from './rows.js';

const HOVER_DELAY = 80;                                    // 鼠标停这么久（毫秒）才开始放，划过去的不算

/** on：{ hoverOn() 悬停试听开着没有, play(id, t), stop(), leave() 鼠标离开列表, act(动作, ids), menu(ids, x, y), retry() } */
export function mountList(el, on) {
  let shown = [];                                          // 现在列表里的歌（带序号）
  const sel = new Set();
  let anchor = null, hoverTimer = 0, playingId = null;
  const rowOf = (id) => el.querySelector(`.list-item[data-id="${CSS.escape(id)}"]`);
  const paintSelection = () => $$('.list-item', el).forEach((r) => r.classList.toggle('is-selected', sel.has(r.dataset.id)));
  /** 要操作哪几首：点的这首在选中的里面就是选中的全部（按列表顺序），不然就是这一首。 */
  const targets = (id) => (sel.has(id) && sel.size > 1 ? shown.filter((s) => sel.has(s.id)).map((s) => s.id) : [id]);

  function fill(html, busy = false) {
    el.setAttribute('aria-busy', String(busy));
    el.innerHTML = html;
    hookWaves(el);
  }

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
    const label = ids.length > 1 ? `${ids.length} 首歌` : first?.title || '';
    startDrag(e, ids, first?.hasCover ? thumbUrl(first.id) : '', label, held && { name: held.file, url: audioUrl(held.id) });
  });

  const api = {
    /** songs 是 visibleSongs 算好的（带序号）；look(歌) → { moodOf, starred, compared }。 */
    showSongs(songs, look) {
      shown = songs;
      const here = new Set(songs.map((s) => s.id));
      [...sel].forEach((id) => here.has(id) || sel.delete(id));
      fill(songs.map((s) => rowHtml(s, { ...look(s), selected: sel.has(s.id) })).join(''));
      const id = playingId;
      playingId = null;
      if (id) api.paintPlayback({ id, keep: true });           // 重画后正在放的那首照样标出来，进度下一帧就跟上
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
    /** 列表照旧留着，最上面加一条出错的说明（已经有了就不重复加）。 */
    warnAbove(message) {
      if (!el.querySelector(':scope > .error-message')) el.insertAdjacentHTML('afterbegin', errorHtml(message));
    },
    /** 正在放哪首、放到哪：那一行变朱红、封面上出跳动的小条、波形（或细进度线）走进度、时长换成已放的时间。id 为空就是没在放。 */
    paintPlayback({ id, t = 0, dur = 0, keep = false }) {
      if (playingId && playingId !== id) {
        const old = rowOf(playingId);
        old?.classList.remove('is-playing');
        if (old) $('.list-item-duration', old).textContent = durationLabel(+old.dataset.dur);
      }
      playingId = id || null;
      const row = playingId && rowOf(playingId);
      if (!row) return;
      row.classList.add('is-playing');
      if (keep) return;
      const frac = t / (dur || +row.dataset.dur || 1);
      setProgress($('.waveform', row), frac);
      setProgress($('.list-item-progress', row), frac);
      $('.list-item-duration', row).textContent = durationLabel(t);
    },
    /** 选中的歌（按列表顺序）。 */
    selected: () => shown.filter((s) => sel.has(s.id)).map((s) => s.id),
    clearSelection() {
      sel.clear();
      paintSelection();
    },
    /** 只改一行上的按钮亮不亮（星标、比较区），不重画整个列表。 */
    paintButton(id, act, lit) {
      const b = rowOf(id)?.querySelector(`[data-act="${act}"]`);
      if (!b) return;
      b.classList.toggle('is-on', lit);
      b.title = buttonLabel(act, lit);
      b.setAttribute('aria-label', b.title);
    },
  };
  return api;
}
