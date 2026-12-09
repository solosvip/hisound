/* 图标：24 格、线宽 1.75，和 DESIGN.md 的零件样张同一套。用 icon('名字') 拿到 SVG。 */
const ICON = {
  search: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
  music: '<path d="M9 17.5V6.25l10-2v11.25"/><circle cx="6.5" cy="17.5" r="2.5"/><circle cx="16.5" cy="15.5" r="2.5"/>',
  sfx: '<path d="M3.75 12h3l2.25-6 3.5 12 3-9 1.75 3h3"/>',
  alert: '<circle cx="12" cy="12" r="8.25"/><path d="M12 7.75v5M12 16.25v.01"/>',
};
export const icon = (name) => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${ICON[name]}</svg>`;

export const LOGO = '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="2" y="6" width="2.5" height="6" rx="1.25"/>'
  + '<rect x="6.75" y="2.5" width="2.5" height="11" rx="1.25"/><rect x="11.5" y="4.5" width="2.5" height="9" rx="1.25"/></svg>';
