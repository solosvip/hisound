/* 底部比较区：把几首候选放进来（最多 6 首），按 1～6 切到第几首，接着同一个时间位置播放，方便对比同一段落哪首更合适。
   卡片上有波形和当前位置；可以移出一首、一键清空、收起。放进来的歌和收没收起，记在浏览器里，下次打开还在。 */
import { $, $$, esc, fractionAt } from './dom.js';
import { icon } from './icons.js';
import { thumbUrl } from './api.js';
import { hookWaves, setProgress, waveHtml } from './waveform.js';
import { durationLabel } from './library.js';
import { acceptDrops } from './drag.js';

export const MAX = 6;

/** on：{ songOf(id) → 歌（不在曲库了回空）, play(id, t), pause(), changed(ids) 放进、移出之后（存起来、刷新列表上的按钮）, folded(收起没有) } */
export function mountCompare(el, on, { ids: saved = [], folded = false } = {}) {
  let ids = saved.slice(0, MAX), active = 0, at = 0, playing = false;
  let ready = false;                                       // 曲库读到之前不知道记着的歌还在不在，先不画卡片
  el.classList.toggle('is-collapsed', folded);
  el.innerHTML = `<div class="compare-dock-head">${icon('compare')}<b>比较区</b><span class="compare-dock-count"></span>
      <span class="compare-dock-hint"></span><div class="spacer"></div>
      <span class="compare-dock-time"></span><button class="button-ghost" data-act="clear">清空</button>
      <button class="icon-button compare-dock-fold" data-act="fold" aria-label="收起比较区">${icon('chev')}</button></div>
    <div class="compare-dock-cards"></div>`;
  const cards = $('.compare-dock-cards', el);

  const cardHtml = (s, i) => `<div class="compare-card${i === active ? ' is-active' : ''}" data-i="${i}" title="${esc(s.title)}">
      <span class="cover">${s.hasCover ? `<img src="${thumbUrl(s.id)}" alt="" draggable="false">` : icon('music')}</span>
      <div class="compare-card-body"><div class="compare-card-title"><kbd class="kbd">${i + 1}</kbd><span>${esc(s.title)}</span></div>${waveHtml(s.id)}</div>
      <button class="compare-card-remove" data-act="out" aria-label="移出比较区">${icon('x')}</button></div>`;
  const SLOT = `<div class="drop-slot">${icon('drop')}<b>把歌拖到这里</b>· 最多 ${MAX} 首</div>`;

  function paintTime() {
    $('.compare-dock-time', el).textContent = ids.length ? `同一位置 ${durationLabel(at)}` : '';
    $$('.compare-card', el).forEach((c) => {
      const s = on.songOf(ids[c.dataset.i]);
      if (s) setProgress($('.waveform', c), at / (s.dur || 1));
    });
  }

  function render() {
    if (ready) ids = ids.filter((id) => on.songOf(id));
    active = Math.max(0, Math.min(active, ids.length - 1));
    $('.compare-dock-count', el).textContent = `${ids.length} / ${MAX}`;
    $('.compare-dock-hint', el).innerHTML = ids.length
      ? `按 ${ids.map((_, i) => `<kbd class="kbd">${i + 1}</kbd>`).join(' ')} 切换，接着同一位置播放`
      : '把想对比的几首拖进来，按数字键切换着听';
    $('[data-act="clear"]', el).disabled = !ids.length;
    cards.innerHTML = (ready ? ids.map((id, i) => cardHtml(on.songOf(id), i)).join('') : '') + (ids.length < MAX ? SLOT : '');
    hookWaves(cards);
    paintTime();
  }

  /** 切到第 i 首（从 0 数），从同一个位置放；这首没那么长就从头放。 */
  function switchTo(i, t = at) {
    if (i >= ids.length) return;
    const s = on.songOf(ids[i]);
    active = i;
    at = t >= 0 && t < (s?.dur || 0) - 0.5 ? t : 0;
    $$('.compare-card', el).forEach((c) => c.classList.toggle('is-active', +c.dataset.i === i));
    on.play(ids[i], at);
  }

  const changed = () => {
    render();
    on.changed(ids);
  };

  el.addEventListener('click', (e) => {
    const act = e.target.closest('[data-act]')?.dataset.act, card = e.target.closest('.compare-card');
    if (act === 'fold') {
      el.classList.toggle('is-collapsed');
      return on.folded(el.classList.contains('is-collapsed'));
    }
    if (act === 'clear') {
      if (playing) on.pause();
      ids = [];
      at = 0;
      return changed();
    }
    if (!card) return;
    const i = +card.dataset.i;
    if (act === 'out') {
      if (playing && i === active) on.pause();
      ids.splice(i, 1);
      if (i < active) active--;
      return changed();
    }
    const wave = e.target.closest('.waveform');
    const s = on.songOf(ids[i]);
    switchTo(i, wave && s ? fractionAt(wave, e.clientX) * s.dur : at);
  });
  acceptDrops(el, { find: () => el, cls: 'is-over', onDrop: (_, got) => api.add(got) });

  const api = {
    /** 放进来；回一句给人看的话（放进了几首，或为什么没放）。 */
    add(more) {
      const fresh = more.filter((id) => !ids.includes(id));
      if (!fresh.length) return { ok: false, message: more.length > 1 ? '这几首已经在比较区里了' : '已经在比较区里了' };
      if (ids.length >= MAX) return { ok: false, message: `比较区已经放满 ${MAX} 首了，先移出一首再放` };
      if (ids.length + fresh.length > MAX) return { ok: false, message: `比较区最多放 ${MAX} 首，这次只能再放 ${MAX - ids.length} 首` };
      ids.push(...fresh);
      el.classList.remove('is-collapsed');
      on.folded(false);
      changed();
      const first = on.songOf(fresh[0]);
      return { ok: true, message: fresh.length > 1 ? `${fresh.length} 首歌放进了比较区` : `「${first?.title}」放进了比较区` };
    },
    /** 移出这几首；回一句给人看的话。 */
    remove(out) {
      const gone = out.filter((id) => ids.includes(id));
      if (!gone.length) return '';
      if (playing && gone.includes(ids[active])) on.pause();
      const activeId = ids[active];
      ids = ids.filter((id) => !gone.includes(id));
      active = Math.max(0, ids.indexOf(activeId));
      changed();
      return gone.length > 1 ? `${gone.length} 首歌移出了比较区` : `「${on.songOf(gone[0])?.title}」移出了比较区`;
    },
    has: (id) => ids.includes(id),
    ids: () => ids.slice(),
    /** 曲库读到了、变了（删了歌）：不在了的拿掉，重画。 */
    refresh() {
      ready = true;
      const before = ids.length;
      render();
      if (ids.length !== before) on.changed(ids);
    },
    switchTo,
    /** 空格：比较区正在放就暂停在原处，没在放就从当前位置接着放。 */
    toggle() {
      if (!ids.length) return false;
      if (playing) on.pause();
      else switchTo(active);
      return true;
    },
    /** 播放的样子（只在比较区放的时候 mine 为真）：位置跟着走。 */
    paint({ t, playing: now }, mine) {
      playing = mine && now;
      if (mine) at = t;
      paintTime();
    },
  };
  render();
  return api;
}
