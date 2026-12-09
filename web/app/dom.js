/* 页面里到处要用的小工具：找元素、把文字转义后放进 HTML、读设计令牌的数值。 */
export const $ = (sel, el = document) => el.querySelector(sel);
export const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];

const ENTITIES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
export const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ENTITIES[c]);
/** 拖的是不是文件（从访达拖进来的），不是页面里的字或歌。 */
export const hasFiles = (e) => [...(e.dataTransfer?.types || [])].includes('Files');

/** 令牌的数值（像素），比如 token('--spacing-sm') → 8。 */
export const token = (name) => parseFloat(getComputedStyle(document.documentElement).getPropertyValue(name));

/** 鼠标在这块东西的横向第几成（0～1）。 */
export function fractionAt(el, clientX) {
  const r = el.getBoundingClientRect();
  return r.width ? Math.min(1, Math.max(0, (clientX - r.left) / r.width)) : 0;
}
