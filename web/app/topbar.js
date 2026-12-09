/* 顶栏：标题和首数，添加音乐、排序菜单、悬停试听开关、音量。
   下面正在显示的那一块往下滚了，顶栏底下出一条细线。排序、悬停试听、音量两边都有（音效的排序名字不同）；添加音乐只在看音乐时出现。 */
import { $, $$ } from './dom.js';
import { icon } from './icons.js';
import { SFX_SORT_NAMES, SORTS } from './library.js';

/** scrollers：顶栏下面可能显示的几块（同一时间只显示一块）。on：{ add() 点了添加音乐, sort(名字), hover(开不开), volume(0～1) }。返回 paint。 */
export function mountTopbar(el, scrollers, on) {
  el.innerHTML = `<div class="page-title"><h1></h1><span class="page-title-count"></span></div><div class="spacer"></div>
    <button class="button-tool" data-act="add" data-for="music">${icon('plus')}添加音乐</button>
    <div class="menu-anchor"><button class="button-tool" data-act="sort" aria-haspopup="menu" aria-expanded="false">
        ${icon('sort')}<span class="sort-label"></span>${icon('chev', true)}</button>
      <div class="menu" role="menu">${Object.entries(SORTS).map(([key, s]) => `<button class="menu-item" role="menuitemradio" data-sort="${key}">`
        + `${icon('check')}<span>${s.name}</span></button>`).join('')}</div></div>
    <button class="button-tool" data-act="hover" aria-pressed="true">${icon('ear')}悬停试听<span class="switch"></span></button>
    <label class="slider" title="试听音量">${icon('vol')}<input type="range" min="0" max="100" aria-label="试听音量"></label>`;
  const menu = $('.menu', el), sortButton = $('[data-act="sort"]', el), volume = $('.slider input', el);
  const updateLine = () => el.classList.toggle('is-lined', scrollers.some((s) => !s.hidden && s.scrollTop > 0));
  scrollers.forEach((s) => s.addEventListener('scroll', updateLine, { passive: true }));

  const openMenu = (open) => {
    menu.classList.toggle('is-open', open);
    sortButton.classList.toggle('is-active', open);
    sortButton.setAttribute('aria-expanded', String(open));
    if (open) $('.menu-item.is-checked', menu)?.focus();
  };
  sortButton.addEventListener('click', () => openMenu(!menu.classList.contains('is-open')));
  menu.addEventListener('click', (e) => {
    const b = e.target.closest('[data-sort]');
    if (!b) return;
    openMenu(false);
    sortButton.focus();
    on.sort(b.dataset.sort);
  });
  menu.addEventListener('keydown', (e) => {
    const items = $$('.menu-item', menu), at = items.indexOf(document.activeElement), step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (step) {
      e.preventDefault();
      items[(at + step + items.length) % items.length].focus();
    }
  });
  document.addEventListener('mousedown', (e) => { if (!e.target.closest('.menu-anchor')) openMenu(false); });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && menu.classList.contains('is-open')) {
      e.stopPropagation();
      openMenu(false);
      sortButton.focus();
    }
  }, true);
  $('[data-act="add"]', el).addEventListener('click', () => on.add());
  $('[data-act="hover"]', el).addEventListener('click', (e) => on.hover(e.currentTarget.getAttribute('aria-pressed') !== 'true'));
  volume.addEventListener('input', () => {
    volume.style.setProperty('--v', `${volume.value}%`);
    on.volume(volume.value / 100);
  });

  return {
    /** mode：'music' | 'sfx'，决定排序菜单上用哪套名字。 */
    paint({ title, count = '', sort, hover, volume: v, mode = 'music' }) {
      const name = (key) => (mode === 'sfx' ? SFX_SORT_NAMES[key] : SORTS[key].name);
      $('h1', el).textContent = title;
      $('.page-title-count', el).textContent = count;
      $('.sort-label', el).textContent = name(sort);
      $$('.menu-item', menu).forEach((b) => {
        $('span', b).textContent = name(b.dataset.sort);
        const checked = b.dataset.sort === sort;
        b.classList.toggle('is-checked', checked);
        b.setAttribute('aria-checked', String(checked));
      });
      const hoverButton = $('[data-act="hover"]', el);
      hoverButton.setAttribute('aria-pressed', String(hover));
      $('.switch', hoverButton).classList.toggle('is-on', hover);
      if (document.activeElement !== volume) {
        volume.value = Math.round(v * 100);
        volume.style.setProperty('--v', `${volume.value}%`);
      }
      updateLine();
    },
  };
}
