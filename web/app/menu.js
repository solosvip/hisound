/* 右键菜单：跟着鼠标出现（DESIGN.md 的 menu 零件）。每一项 { label, onSelect, checked, danger, dot }，'-' 是一条分隔线。
   点菜单外面、按 Esc、滚动、窗口变化都会关掉；上下方向键挑、回车选。 */
import { $$, esc, token } from './dom.js';
import { icon } from './icons.js';

let open = null;                                           // { el, items, restore }

function itemHtml(it, i) {
  if (it === '-') return '<div class="menu-divider" role="separator"></div>';
  const cls = `menu-item${it.checked ? ' is-checked' : ''}${it.danger ? ' is-danger' : ''}`;
  const role = it.checked === undefined ? 'role="menuitem"' : `role="menuitemcheckbox" aria-checked="${it.checked}"`;
  const dot = it.dot ? `<i class="mood-dot mood-dot-${it.dot}"></i>` : '';
  return `<button class="${cls}" ${role} data-i="${i}">${icon('check')}${dot}<span>${esc(it.label)}</span></button>`;
}

export function closeMenu() {
  if (!open) return;
  const { el, restore } = open;
  open = null;
  el.remove();
  restore?.focus?.();
}

export const menuIsOpen = () => !!open;

/** 在 (x, y) 打开菜单。 */
export function openMenu(x, y, items) {
  closeMenu();
  const el = document.createElement('div');
  el.className = 'menu is-context';
  el.setAttribute('role', 'menu');
  el.tabIndex = -1;
  el.innerHTML = items.map(itemHtml).join('');
  document.body.append(el);
  const gap = token('--spacing-sm'), r = el.getBoundingClientRect();   // 贴着窗口边时往里收，不伸出去
  el.style.left = `${Math.max(gap, Math.min(x, innerWidth - r.width - gap))}px`;
  el.style.top = `${y + r.height > innerHeight - gap ? Math.max(gap, y - r.height) : y}px`;
  open = { el, items, restore: document.activeElement };
  requestAnimationFrame(() => el.classList.add('is-open'));
  el.addEventListener('click', (e) => {
    const b = e.target.closest('[data-i]');
    if (!b) return;
    const item = items[b.dataset.i];
    closeMenu();
    item.onSelect();
  });
  el.addEventListener('keydown', (e) => {
    const buttons = $$('.menu-item', el), at = buttons.indexOf(document.activeElement);
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (step) {
      e.preventDefault();
      buttons[at < 0 ? (step > 0 ? 0 : buttons.length - 1) : (at + step + buttons.length) % buttons.length].focus();
    }
  });
  el.focus({ preventScroll: true });                       // 焦点先放在菜单上（不亮任何一项），按方向键再挑
}

document.addEventListener('mousedown', (e) => { if (open && !open.el.contains(e.target)) closeMenu(); }, true);
document.addEventListener('keydown', (e) => {
  if (open && e.key === 'Escape') {
    e.stopPropagation();                                   // Esc 只关菜单，不顺带清空搜索、取消选中
    closeMenu();
  }
}, true);
['resize', 'blur'].forEach((type) => addEventListener(type, closeMenu));
document.addEventListener('scroll', closeMenu, { capture: true, passive: true });
