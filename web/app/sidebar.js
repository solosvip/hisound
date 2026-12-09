/* 左边栏：品牌、「音乐｜音效」两格切换、搜索框、导航、曲库总量。音效还没做，切过去只有一个「全部音效」。
   带 data-for 的部分只在看音乐（music）或音效（sfx）时出现，由入口统一切换。 */
import { $, $$ } from './dom.js';
import { icon, LOGO } from './icons.js';

/** 两格切换的每一格：看什么、叫什么、切过去显示右边哪一块。 */
export const MODES = [{ mode: 'music', label: '音乐', panel: 'list' }, { mode: 'sfx', label: '音效', panel: 'sfx' }];

/** 搭好左边栏。onMode(mode) 切音乐、音效时调；onQuery(词) 搜索框里的字变了时调。返回 paint、focusSearch、clearSearch。 */
export function mountSidebar(el, { onMode, onQuery }) {
  el.innerHTML = `
    <div class="brand"><span class="brand-logo">${LOGO}</span><b>hiSound</b></div>
    <div class="segmented" role="tablist" aria-label="音乐和音效" style="--segmented-count: ${MODES.length}">
      ${MODES.map((m) => `<button class="segmented-item" role="tab" data-mode="${m.mode}" aria-controls="${m.panel}">${m.label}</button>`).join('')}</div>
    <label class="search-field" data-for="music">${icon('search')}
      <input type="search" placeholder="搜索歌名、歌手" aria-label="搜索歌名、歌手" autocomplete="off" spellcheck="false"><kbd class="kbd">⌘F</kbd></label>
    <nav class="app-nav" data-for="music"><a class="nav-item is-active" aria-current="page">${icon('music')}全部歌曲<span class="nav-item-count"></span></a></nav>
    <nav class="app-nav" data-for="sfx"><a class="nav-item is-active" aria-current="page">${icon('sfx')}全部音效</a></nav>
    <div class="app-sidebar-foot"></div>`;
  const tabs = $$('.segmented-item', el), input = $('input', el);
  const clearSearch = () => {
    input.value = '';
    onQuery('');
  };

  tabs.forEach((tab) => tab.addEventListener('click', () => onMode(tab.dataset.mode)));
  $('.segmented', el).addEventListener('keydown', (e) => {               // 左右方向键在两格之间换
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!step) return;
    const next = tabs[(tabs.indexOf(document.activeElement) + step + tabs.length) % tabs.length];
    next.focus();
    onMode(next.dataset.mode);
  });
  input.addEventListener('input', () => onQuery(input.value));
  input.addEventListener('keydown', (e) => {                            // 搜索框里按 Esc：有字先清空，没字离开搜索框
    if (e.key !== 'Escape') return;
    e.stopPropagation();
    if (input.value) clearSearch();
    else input.blur();
  });

  return {
    paint({ mode, total, hours, ready }) {
      tabs.forEach((tab, i) => {
        const on = tab.dataset.mode === mode;
        tab.classList.toggle('is-active', on);
        tab.setAttribute('aria-selected', on);
        tab.tabIndex = on ? 0 : -1;
        if (on) $('.segmented', el).style.setProperty('--segmented-index', i);
      });
      $('.nav-item-count', el).textContent = ready ? total : '';
      $('.app-sidebar-foot', el).textContent = ready && mode === 'music' ? `${total} 首 · ${hours} 小时` : '';
    },
    focusSearch() {
      input.focus();
      input.select();
    },
    clearSearch,
  };
}
