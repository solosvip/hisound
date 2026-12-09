/* 一首一行的 HTML（DESIGN.md 的 list-item 零件）。从左到右：序号、封面、歌名歌手、情绪、波形、小标记、时长、四个按钮
   （星标、在访达中显示、加入比较区、永久删除）。入库日期不显示（维护者 12-09 定）。
   小标记两个都画上，哪个露出来由样式按对应按钮亮没亮、按钮收没收起决定，所以点星标、放进比较区时不用另外改它。 */
import { esc } from './dom.js';
import { icon } from './icons.js';
import { thumbUrl } from './api.js';
import { waveHtml } from './waveform.js';
import { durationLabel } from './library.js';

export const NO_COVER = icon('music');

/** 星标、比较两个按钮亮着和不亮时的说明。 */
const LABELS = { star: ['星标', '取消星标'], cmp: ['加入比较区', '移出比较区'] };
export const buttonLabel = (act, lit) => LABELS[act][lit ? 1 : 0];

const mark = (act, ic) => `<span class="list-item-mark" data-mark="${act}">${icon(ic, true)}</span>`;
const MARKS = mark('star', 'star') + mark('cmp', 'compare');
const button = (act, label, ic, cls = '') => `<button class="icon-button${cls}" data-act="${act}" title="${label}" aria-label="${label}">${icon(ic)}</button>`;

/** look：{ moodOf(编号) → 情绪, starred, compared, selected } */
export function rowHtml(song, look) {
  const cover = song.hasCover ? `<img src="${thumbUrl(song.id)}" alt="" loading="lazy" draggable="false">` : NO_COVER;
  const moods = (song.moods || []).map(look.moodOf).filter(Boolean);
  const tags = moods.map((m) => `<span class="mood-tag mood-tag-${m.color}">${esc(m.name)}</span>`).join('');
  const tagsTitle = moods.length ? ` title="${esc(moods.map((m) => m.name).join('、'))}"` : '';
  return `<div class="list-item${look.selected ? ' is-selected' : ''}" data-id="${esc(song.id)}" data-dur="${song.dur}" draggable="true">
    <span class="list-item-index">${song.index}</span>
    <span class="cover">${cover}<span class="cover-eq"><i></i><i></i><i></i></span>
      <button class="cover-play" data-act="play" aria-label="试听">${icon('play')}</button></span>
    <div class="list-item-text"><div class="list-item-title">${esc(song.title)}</div><div class="list-item-artist">${esc(song.artist || '未知歌手')}</div></div>
    <div class="list-item-tags"${tagsTitle}>${tags}</div>
    ${waveHtml(song.id)}
    <span class="list-item-marks" aria-hidden="true">${MARKS}</span>
    <span class="list-item-duration">${durationLabel(song.dur)}</span>
    <span class="list-item-progress" title="点一下跳到这里"></span>
    <div class="list-item-actions">${button('star', buttonLabel('star', look.starred), 'star', look.starred ? ' is-on' : '')}
      ${button('finder', '在访达中显示', 'finder')}${button('cmp', buttonLabel('cmp', look.compared), 'compare', look.compared ? ' is-on' : '')}
      ${button('delete', '永久删除', 'trash', ' is-danger')}</div></div>`;
}

export const SKELETON = '<div class="list-item is-skeleton" aria-hidden="true"><span class="list-item-index"></span><span class="cover"></span>'
  + '<div class="list-item-text"><div class="list-item-title"></div><div class="list-item-artist"></div></div></div>';

export const emptyHtml = (title, detail) => `<div class="empty-state"><div class="empty-state-title">${esc(title)}</div>`
  + `<div class="empty-state-detail">${esc(detail)}</div></div>`;

export const errorHtml = (message) => `<div class="error-message" role="alert">${icon('alert')}<span>${esc(message)}</span>`
  + '<button class="button-ghost" data-act="retry">重试</button></div>';
