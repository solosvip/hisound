/* 列表：把算好的歌画成一首一行；还有加载中的骨架、空列表、出错这几种样子。行的结构照 DESIGN.md 的 list-item 零件。 */
import { esc } from './dom.js';
import { icon } from './icons.js';
import { thumbUrl } from './api.js';
import { hookWaves, waveHtml } from './waveform.js';
import { addedLabel, addedTitle, durationLabel } from './library.js';

const NO_COVER = icon('music');

function rowHtml(song, index, now) {
  const cover = song.hasCover ? `<img src="${thumbUrl(song.id)}" alt="" loading="lazy" draggable="false">` : NO_COVER;
  return `<div class="list-item" data-id="${esc(song.id)}">
    <span class="list-item-index">${index}</span><span class="cover">${cover}</span>
    <div class="list-item-text"><div class="list-item-title">${esc(song.title)}</div><div class="list-item-artist">${esc(song.artist || '未知歌手')}</div></div>
    ${waveHtml(song.id)}
    <span class="list-item-date" title="${addedTitle(song.added)}">${addedLabel(song.added, now)}</span>
    <span class="list-item-duration">${durationLabel(song.dur)}</span></div>`;
}

const SKELETON = '<div class="list-item is-skeleton" aria-hidden="true"><span class="list-item-index"></span><span class="cover"></span>'
  + '<div class="list-item-text"><div class="list-item-title"></div><div class="list-item-artist"></div></div></div>';

/** 列表区开始用之前调一次：封面图拿不到时换成音符（error 事件不冒泡，只能在捕获阶段接）。 */
export function initList(el) {
  el.addEventListener('error', (e) => {
    if (e.target.matches?.('.cover img')) e.target.outerHTML = NO_COVER;
  }, true);
}

export function showSongs(el, songs, now = new Date()) {
  el.setAttribute('aria-busy', 'false');
  el.innerHTML = songs.map((s, i) => rowHtml(s, i + 1, now)).join('');
  hookWaves(el);
}

export function showSkeleton(el, rows = 24) {
  el.setAttribute('aria-busy', 'true');
  el.innerHTML = SKELETON.repeat(rows);
}

export function showEmpty(el, title, detail) {
  el.setAttribute('aria-busy', 'false');
  el.innerHTML = `<div class="empty-state"><div class="empty-state-title">${esc(title)}</div><div class="empty-state-detail">${esc(detail)}</div></div>`;
  hookWaves(el);
}

export function showError(el, message, onRetry) {
  el.setAttribute('aria-busy', 'false');
  el.innerHTML = `<div class="error-message" role="alert">${icon('alert')}<span>${esc(message)}</span><button class="button-ghost">重试</button></div>`;
  el.querySelector('.error-message button').addEventListener('click', onRetry);
  hookWaves(el);
}
