/* 图标：24 格、线宽 1.75，和 DESIGN.md 的零件样张同一套。icon('名字') 拿到 SVG；播放、叉、下拉箭头是小号（12）。 */
const ICON = {
  search: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
  music: '<path d="M9 17.5V6.25l10-2v11.25"/><circle cx="6.5" cy="17.5" r="2.5"/><circle cx="16.5" cy="15.5" r="2.5"/>',
  sfx: '<path d="M3.75 12h3l2.25-6 3.5 12 3-9 1.75 3h3"/>',
  alert: '<circle cx="12" cy="12" r="8.25"/><path d="M12 7.75v5M12 16.25v.01"/>',
  star: '<path d="M12 3.8l2.5 5.1 5.6.8-4.05 3.95.95 5.6L12 16.6l-5 2.65.95-5.6L3.9 9.7l5.6-.8z"/>',
  finder: '<path d="M3.75 7.25a2 2 0 0 1 2-2h3.6l2 2h6.9a2 2 0 0 1 2 2v7.5a2 2 0 0 1-2 2H5.75a2 2 0 0 1-2-2z"/><path d="M3.75 10.25h16.5"/>',
  folder: '<path d="M3.75 7.25a2 2 0 0 1 2-2h3.6l2 2h6.9a2 2 0 0 1 2 2v7.5a2 2 0 0 1-2 2H5.75a2 2 0 0 1-2-2z"/>',
  inbox: '<path d="M3.75 13h4.5l1.5 2.75h4.5l1.5-2.75h4.5"/>'
    + '<path d="M5.9 6.4a2 2 0 0 1 1.8-1.15h8.6a2 2 0 0 1 1.8 1.15l2.15 4.85v5.5a2 2 0 0 1-2 2H5.75a2 2 0 0 1-2-2v-5.5z"/>',
  compare: '<rect x="3.75" y="5" width="6.75" height="14" rx="1.75"/><rect x="13.5" y="5" width="6.75" height="14" rx="1.75"/>',
  trash: '<path d="M4.75 7h14.5M9.75 7V5.25a1 1 0 0 1 1-1h2.5a1 1 0 0 1 1 1V7"/>'
    + '<path d="M6.75 7l.8 11.05a2 2 0 0 0 2 1.85h4.9a2 2 0 0 0 2-1.85L17.25 7M10.25 10.75v5.5M13.75 10.75v5.5"/>',
  plus: '<path d="M12 5.5v13M5.5 12h13"/>',
  vol: '<path d="M4.5 9.5h3l4-3.5v12l-4-3.5h-3z"/><path d="M15.5 9.25a4 4 0 0 1 0 5.5"/><path d="M18.25 6.75a7.5 7.5 0 0 1 0 10.5"/>',
  chev: '<path d="m7 10 5 5 5-5"/>',
  clock: '<circle cx="12" cy="12" r="8.25"/><path d="M12 7.75V12l2.75 1.75"/>',
  x: '<path d="M7 7l10 10M17 7 7 17"/>',
  sort: '<path d="M8 5v14M4.75 15.75 8 19l3.25-3.25M16 19V5M12.75 8.25 16 5l3.25 3.25"/>',
  ear: '<path d="M4.75 15v-2.75a7.25 7.25 0 0 1 14.5 0V15"/><rect x="3.75" y="13.5" width="4" height="6" rx="1.5"/>'
    + '<rect x="16.25" y="13.5" width="4" height="6" rx="1.5"/>',
  play: '<path d="M8.5 6.1v11.8a.75.75 0 0 0 1.14.64l9.5-5.9a.75.75 0 0 0 0-1.28l-9.5-5.9a.75.75 0 0 0-1.14.64z" fill="currentColor" stroke="none"/>',
  upload: '<path d="M12 14.5V4.75M8.25 8.5 12 4.75l3.75 3.75"/><path d="M4.5 15v2.5a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V15"/>',
  drop: '<path d="M12 4.5v9.5M8.25 10.5 12 14.25l3.75-3.75"/><path d="M4.5 15v2.5a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V15"/>',
  check: '<path d="m5.5 12.5 4 4 9-9"/>',
  settings: '<path d="M9.97 6.09L10.33 3.41L13.67 3.41L14.03 6.09A6.25 6.25 0 0 1 16.1 7.28L18.6 6.26L20.27 9.15L18.14 10.81'
    + 'A6.25 6.25 0 0 1 18.14 13.19L20.27 14.85L18.6 17.74L16.1 16.72A6.25 6.25 0 0 1 14.03 17.91L13.67 20.59L10.33 20.59L9.97 17.91'
    + 'A6.25 6.25 0 0 1 7.9 16.72L5.4 17.74L3.73 14.85L5.86 13.19A6.25 6.25 0 0 1 5.86 10.81L3.73 9.15L5.4 6.26L7.9 7.28'
    + 'A6.25 6.25 0 0 1 9.97 6.09Z"/>'
    + '<circle cx="12" cy="12" r="2.5"/>',
};
const SMALL = new Set(['play', 'x']);

export const icon = (name, small = SMALL.has(name)) => `<svg class="icon${small ? ' is-small' : ''}${name === 'star' ? ' is-fillable' : ''}" `
  + `viewBox="0 0 24 24" aria-hidden="true">${ICON[name]}</svg>`;

export const LOGO = '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="2" y="6" width="2.5" height="6" rx="1.25"/>'
  + '<rect x="6.75" y="2.5" width="2.5" height="11" rx="1.25"/><rect x="11.5" y="4.5" width="2.5" height="9" rx="1.25"/></svg>';
