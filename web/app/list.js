/* 列表：把算好的歌画成一首一行；还有加载中的骨架、空列表、出错这几种样子。行的结构照 DESIGN.md 的 list-item 零件。 */
import { esc } from './dom.js';
import { icon } from './icons.js';
import { thumbUrl } from './api.js';
import { hookWaves, waveHtml } from './waveform.js';
import { addedLabel, addedTitle, durationLabel } from './library.js';

const NO_COVER = icon('music');

function rowHtml(song, now) {
  const cover = song.hasCover ? `<img src="${thumbUrl(song.id)}" alt="" loading="lazy" draggable="false">` : NO_COVER;
  return `<div class="list-item" data-id="${esc(song.id)}">
    <span class="list-item-index">${song.index}</span><span class="cover">${cover}</span>
    <div class="list-item-text"><div class="list-item-title">${esc(song.title)}</div><div class="list-item-artist">${esc(song.artist || '未知歌手')}</div></div>
    ${waveHtml(song.id)}
    <span class="list-item-date" title="${addedTitle(song.added)}">${addedLabel(song.added, now)}</span>
    <span class="list-item-duration">${durationLabel(song.dur)}</span></div>`;
}

const SKELETON = '<div class="list-item is-skeleton" aria-hidden="true"><span class="list-item-index"></span><span class="cover"></span>'
  + '<div class="list-item-text"><div class="list-item-title"></div><div class="list-item-artist"></div></div></div>';

const errorHtml = (message) => `<div class="error-message" role="alert">${icon('alert')}<span>${esc(message)}</span>`
  + '<button class="button-ghost">重试</button></div>';

/** 换掉整块内容；里面的波形重新开始看着（换下去的那批不再管）。 */
function fill(el, html, busy = false) {
  el.setAttribute('aria-busy', String(busy));
  el.innerHTML = html;
  hookWaves(el);
}

/** 列表区开始用之前调一次：封面图拿不到时换成音符（error 事件不冒泡，只能在捕获阶段接）；点「重试」时调 onRetry。 */
export function initList(el, { onRetry }) {
  el.addEventListener('error', (e) => {
    if (e.target.matches?.('.cover img')) e.target.outerHTML = NO_COVER;
  }, true);
  el.addEventListener('click', (e) => {
    if (e.target.closest('.error-message .button-ghost')) onRetry();
  });
}

/** songs 是 visibleSongs 算好的（带序号）。 */
export const showSongs = (el, songs, now = new Date()) => fill(el, songs.map((s) => rowHtml(s, now)).join(''));
export const showSkeleton = (el, rows = 24) => fill(el, SKELETON.repeat(rows), true);
export const showEmpty = (el, title, detail) => fill(el, `<div class="empty-state"><div class="empty-state-title">${esc(title)}</div>`
  + `<div class="empty-state-detail">${esc(detail)}</div></div>`);
export const showError = (el, message) => fill(el, errorHtml(message));

/** 列表照旧留着，最上面加一条出错的说明（已经有了就不重复加）。 */
export function warnAbove(el, message) {
  if (!el.querySelector(':scope > .error-message')) el.insertAdjacentHTML('afterbegin', errorHtml(message));
}
