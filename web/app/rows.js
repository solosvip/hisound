/* 一首一行的 HTML（DESIGN.md 的 list-item 零件；音效也用它，见 sfxRowHtml）。从左到右：序号、封面、歌名歌手、情绪、波形、小标记、时长、四个按钮
   （星标、在访达中显示、加入比较区、永久删除）。入库日期不显示（维护者 12-09 定）。
   小标记两个都画上，哪个露出来由样式按对应按钮亮没亮、按钮收没收起决定，所以点星标、放进比较区时不用另外改它。 */
import { esc } from './dom.js';
import { icon } from './icons.js';
import { thumbUrl } from './api.js';
import { waveHtml } from './waveform.js';
import { durationLabel, sfxDurationLabel } from './library.js';

export const NO_COVER = icon('music');

/** 星标、比较两个按钮亮着和不亮时的说明。 */
const LABELS = { star: ['星标', '取消星标'], cmp: ['加入比较区', '移出比较区'] };
const buttonLabel = (act, lit) => LABELS[act][lit ? 1 : 0];

const mark = (act, ic) => `<span class="list-item-mark" data-mark="${act}">${icon(ic, true)}</span>`;
const MARKS = mark('star', 'star') + mark('cmp', 'compare');
const button = (act, label, ic, cls = '') => `<button class="icon-button${cls}" data-act="${act}" title="${label}" aria-label="${label}">${icon(ic)}</button>`;
const STAR_FINDER = button('star', buttonLabel('star', false), 'star') + button('finder', '在访达中显示', 'finder');
const DELETE = button('delete', '永久删除', 'trash', ' is-danger');

/** 一行的 HTML。cover：封面那一格里的东西；second：第二行字；tags：情绪标签（null 就不留这一格）；actions：右边的按钮；duration：时长的字。 */
function itemHtml(item, { cover, second, tags = null, tagsTitle = '', actions, duration, cls = '' }) {
  return `<div class="list-item${cls}" data-id="${esc(item.id)}" data-dur="${item.dur}" draggable="true">
    <span class="list-item-index"></span>
    <span class="cover">${cover}<span class="cover-eq"><i></i><i></i><i></i></span>
      <button class="cover-play" data-act="play" aria-label="试听">${icon('play')}</button></span>
    <div class="list-item-text"><div class="list-item-title">${esc(item.title)}</div><div class="list-item-artist">${esc(second)}</div></div>
    ${tags === null ? '' : `<div class="list-item-tags"${tagsTitle}>${tags}</div>`}
    ${waveHtml(item.id)}
    <span class="list-item-marks" aria-hidden="true">${MARKS}</span>
    <span class="list-item-duration">${duration}</span>
    <span class="list-item-progress" title="点一下跳到这里"></span>
    <div class="list-item-actions">${actions}</div></div>`;
}

/** 一首一行里不常变的部分（封面、歌名歌手、情绪、波形……）；moodOf(编号) → 情绪。
    序号、星标和比较亮不亮、选中没有这几样常变，由 paintRow 改在行上：重排时行可以直接挪过去，不用重画，封面、波形不闪。 */
export function rowHtml(song, moodOf) {
  const cover = song.hasCover ? `<img src="${thumbUrl(song)}" alt="" loading="lazy" draggable="false">` : NO_COVER;
  const moods = (song.moods || []).map(moodOf).filter(Boolean);
  const tags = moods.map((m) => `<span class="mood-tag mood-tag-${m.color}">${esc(m.name)}</span>`).join('');
  const tagsTitle = moods.length ? ` title="${esc(moods.map((m) => m.name).join('、'))}"` : '';
  const actions = `${STAR_FINDER}${button('cmp', buttonLabel('cmp', false), 'compare')}${DELETE}`;
  return itemHtml(song, { cover, second: song.artist || '未知歌手', tags, tagsTitle, actions, duration: durationLabel(song.dur) });
}

/** 一个音效一行（规格-04、规格-06）：封面那一格是音效图标，第二行是「大类 · 小类」（effectItem 算好的），时长到 0.1 秒；
    按钮是星标、在访达中显示、永久删除（没有比较区）。 */
export function sfxRowHtml(fx) {
  return itemHtml(fx, { cover: icon('sfx'), second: fx.artist, actions: `${STAR_FINDER}${DELETE}`, duration: sfxDurationLabel(fx.dur),
    cls: ' sfx-item' });
}

/** 星标、比较按钮亮不亮（连带说明文字）。 */
export function lightButton(row, act, lit) {
  const b = row?.querySelector(`[data-act="${act}"]`);
  if (!b) return;
  b.classList.toggle('is-on', lit);
  b.title = buttonLabel(act, lit);
  b.setAttribute('aria-label', b.title);
}

/** 按钮刚点亮时弹一下、刚熄灭时缩一下（样子在 components.css）；连着点也从头来。 */
export function popButton(row, act) {
  const b = row?.querySelector(`[data-act="${act}"]`);
  if (!b || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  b.classList.remove('is-popping', 'is-dropping');
  void b.offsetWidth;
  b.classList.add(b.classList.contains('is-on') ? 'is-popping' : 'is-dropping');
  b.addEventListener('animationend', () => b.classList.remove('is-popping', 'is-dropping'), { once: true });
}

/** 改一行上常变的几样：序号、星标和比较按钮亮不亮、选中没有。 */
export function paintRow(row, { index, starred, compared, selected }) {
  row.querySelector('.list-item-index').textContent = index;
  lightButton(row, 'star', starred);
  lightButton(row, 'cmp', compared);
  row.classList.toggle('is-selected', selected);
}

export const SKELETON = '<div class="list-item is-skeleton" aria-hidden="true"><span class="list-item-index"></span><span class="cover"></span>'
  + '<div class="list-item-text"><div class="list-item-title"></div><div class="list-item-artist"></div></div></div>';

export const emptyHtml = (title, detail) => `<div class="empty-state"><div class="empty-state-title">${esc(title)}</div>`
  + `<div class="empty-state-detail">${esc(detail)}</div></div>`;

export const errorHtml = (message) => `<div class="error-message" role="alert">${icon('alert')}<span>${esc(message)}</span>`
  + '<button class="button-ghost" data-act="retry">重试</button></div>';
