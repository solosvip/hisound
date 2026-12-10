/* 左边栏：品牌、「音乐｜音效」两格切换、搜索框、导航、分组、总量（在 Mac App 里总量右边是设置的齿轮）。
   音乐：全部歌曲、星标、最近添加，下面是情绪——可以新建（点 +）、改名（双击或右键）、删除（右键），把歌拖上去就归进这个情绪。
   音效（规格-04）：全部音效、星标，下面是分类（音效库的第一层子文件夹，只看不改）。搜索框两边共用。
   带 data-for 的部分只在看音乐（music）或音效（sfx）时出现，由入口统一切换。 */
import { $, $$, esc } from './dom.js';
import { icon, LOGO } from './icons.js';
import { acceptDrops } from './drag.js';

/** 两格切换的每一格：看什么、叫什么、切过去显示右边哪一块。 */
export const MODES = [{ mode: 'music', label: '音乐', panel: 'list' }, { mode: 'sfx', label: '音效', panel: 'sfx' }];
const VIEWS = [{ type: 'all', icon: 'music', label: '全部歌曲' }, { type: 'star', icon: 'star', label: '星标' },
  { type: 'recent', icon: 'clock', label: '最近添加' }];
const SFX_VIEWS = [{ type: 'all', icon: 'sfx', label: '全部音效' }, { type: 'star', icon: 'star', label: '星标' }];
const SEARCH = { music: '搜索歌名、歌手', sfx: '搜索音效名、分类' };
const navHtml = (views) => views.map((v) => `<a class="nav-item" data-view="${v.type}" role="button" tabindex="0">`
  + `${icon(v.icon)}${v.label}<span class="nav-item-count"></span></a>`).join('');
const NAME_MAX = 8;                                        // 和服务那边一样：左边栏放得下的长度

/** on：{ mode(m), query(词), view(视图), createMood(名字) → Promise<做成没有>, renameMood(编号, 名字) → Promise<做成没有>,
          moodMenu(编号, x, y), dropOnMood(编号, ids), refresh() 输入框收起后重画一次，
          settings() 打开设置框（只在 Mac App 里给：给了，左边栏底下才有齿轮） }
    返回 paint、focusSearch、clearSearch、newMood、renameMood。 */
export function mountSidebar(el, on) {
  el.innerHTML = `
    <div class="brand"><span class="brand-logo">${LOGO}</span><b>hiSound</b></div>
    <div class="segmented" role="tablist" aria-label="音乐和音效" style="--segmented-count: ${MODES.length}">
      ${MODES.map((m) => `<button class="segmented-item" role="tab" data-mode="${m.mode}" aria-controls="${m.panel}">${m.label}</button>`).join('')}</div>
    <label class="search-field">${icon('search')}
      <input type="search" placeholder="${SEARCH.music}" aria-label="${SEARCH.music}" autocomplete="off" spellcheck="false"><kbd class="kbd">⌘F</kbd></label>
    <nav class="app-nav" data-for="music">${navHtml(VIEWS)}</nav>
    <div class="sidebar-section-label" data-for="music"><span>情绪</span>
      <button class="icon-button" data-act="new-mood" title="新建情绪" aria-label="新建情绪">${icon('plus')}</button></div>
    <nav class="app-moods" data-for="music"></nav>
    <nav class="app-nav" data-for="sfx">${navHtml(SFX_VIEWS)}</nav>
    <div class="sidebar-section-label" data-for="sfx"><span>分类</span></div>
    <nav class="app-moods app-categories" data-for="sfx"></nav>
    <div class="app-sidebar-foot"><span class="app-sidebar-total"></span>${on.settings
      ? `<button class="icon-button" data-act="settings" title="设置（⌘,）" aria-label="设置">${icon('settings')}</button>` : ''}</div>`;
  const tabs = $$('.segmented-item', el), input = $('.search-field input', el), moodsEl = $('.app-moods[data-for="music"]', el);
  const categoriesEl = $('.app-categories', el);
  let lastCategories = null, lastMode = null;              // 分类名单没变就不重画；换了一边，搜索框换成那边搜的字
  let last = null;                                         // 上一次 paint 的内容：情绪名单没变就不重画（免得打断正在改名的输入框）
  let nextColor = 1;                                       // 新建的情绪会是第几种颜色（服务说了算，画输入框时先用上）

  const clearSearch = () => {
    input.value = '';
    on.query('');
  };

  tabs.forEach((tab) => tab.addEventListener('click', () => on.mode(tab.dataset.mode)));
  $('.segmented', el).addEventListener('keydown', (e) => {               // 左右方向键在两格之间换
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!step) return;
    const next = tabs[(tabs.indexOf(document.activeElement) + step + tabs.length) % tabs.length];
    next.focus();
    on.mode(next.dataset.mode);
  });
  input.addEventListener('input', () => on.query(input.value));
  input.addEventListener('keydown', (e) => {                            // 搜索框里按 Esc：有字先清空，没字离开搜索框
    if (e.key !== 'Escape') return;
    e.stopPropagation();
    if (input.value) clearSearch();
    else input.blur();
  });

  const pick = (e) => {
    const item = e.target.closest('[data-view], [data-mood], [data-category]');
    if (!item || e.target.closest('.nav-item-input')) return;
    if (item.dataset.view) on.view({ type: item.dataset.view });
    else if (item.dataset.mood) on.view({ type: 'mood', id: item.dataset.mood });
    else on.view({ type: 'category', id: item.dataset.category });
  };
  el.addEventListener('click', (e) => {
    if (e.target.closest('[data-act="new-mood"]')) return api.newMood();
    if (e.target.closest('[data-act="settings"]')) return on.settings();
    pick(e);
  });
  el.addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.matches('.nav-item')) pick(e); });
  moodsEl.addEventListener('dblclick', (e) => {
    const m = e.target.closest('[data-mood]');
    if (m) api.renameMood(m.dataset.mood);
  });
  moodsEl.addEventListener('contextmenu', (e) => {
    const m = e.target.closest('[data-mood]');
    if (!m) return;
    e.preventDefault();
    on.moodMenu(m.dataset.mood, e.clientX, e.clientY);
  });
  acceptDrops(moodsEl, { find: (t) => t.closest?.('[data-mood]') || null, cls: 'is-drop-target', onDrop: (m, ids) => on.dropOnMood(m.dataset.mood, ids) });

  /** 在 where（新建时是情绪列表末尾，改名时是那一项）放一个输入框；回车或点别处就交给 submit(名字)，Esc 放弃。 */
  function inlineInput(dot, value, place, submit) {
    if ($('.nav-item-input', el)) return $('.nav-item-input input', el).focus();
    const box = document.createElement('div');
    box.className = 'nav-item-input';
    box.innerHTML = `<i class="mood-dot mood-dot-${dot}"></i><input maxlength="${NAME_MAX}" placeholder="新情绪的名字" aria-label="情绪的名字" spellcheck="false">`;
    const restore = place(box);
    const field = $('input', box);
    field.value = value;
    field.focus();
    field.select();
    let busy = false, closed = false;
    const close = () => {
      closed = true;                                        // 收起时输入框失去焦点，会再来一次 blur：收起了就不再理它
      box.remove();
      restore();
    };
    /** keep：要不要交（回车、点别处交；Esc 不交）。fromBlur：点了别处——没做成（比如重名）就放弃，不把焦点抢回来。 */
    const finish = async (keep, fromBlur = false) => {
      if (busy || closed) return;
      const name = field.value.trim();
      if (!keep || !name || name === value) return close();
      busy = true;
      const ok = await submit(name);
      busy = false;
      if (ok || fromBlur) close();
      else field.focus();                                   // 按回车没做成：输入框留着，改了再按回车
    };
    field.addEventListener('keydown', (e) => {
      e.stopPropagation();
      if (e.key === 'Enter') finish(true);
      if (e.key === 'Escape') finish(false);
    });
    field.addEventListener('blur', () => finish(true, true));
  }

  const api = {
    /** sfx：音效页的 { view, counts: { all, star }, categories: [{ name, count }], ready, total }（规格-04）。 */
    paint({ mode, view, counts, moods, moodColor, ready, total, hours, sfx, query = '' }) {
      nextColor = moodColor || 1;
      tabs.forEach((tab, i) => {
        const on = tab.dataset.mode === mode;
        tab.classList.toggle('is-active', on);
        tab.setAttribute('aria-selected', on);
        tab.tabIndex = on ? 0 : -1;
        if (on) $('.segmented', el).style.setProperty('--segmented-index', i);
      });
      const paintNav = (part, v, n, on) => $$(`.app-nav[data-for="${part}"] [data-view]`, el).forEach((a) => {
        const active = v.type === a.dataset.view;
        a.classList.toggle('is-active', active);
        a.toggleAttribute('aria-current', active);
        $('.nav-item-count', a).textContent = on ? n[a.dataset.view] : '';
      });
      paintNav('music', view, counts, ready);
      paintNav('sfx', sfx.view, sfx.counts, sfx.ready);
      if (mode !== lastMode) {
        lastMode = mode;
        input.value = query;
        input.placeholder = SEARCH[mode];
        input.setAttribute('aria-label', SEARCH[mode]);
      }
      const categoriesKey = JSON.stringify([sfx.categories, sfx.ready, sfx.view]);
      if (categoriesKey !== lastCategories) {
        lastCategories = categoriesKey;
        categoriesEl.innerHTML = sfx.categories.length ? sfx.categories.map((c) => {
          const active = sfx.view.type === 'category' && sfx.view.id === c.name;
          return `<a class="nav-item${active ? ' is-active' : ''}" data-category="${esc(c.name)}" role="button" tabindex="0"${active ? ' aria-current' : ''}>`
            + `${icon('folder')}<span class="nav-item-label">${esc(c.name)}</span><span class="nav-item-count">${c.count}</span></a>`;
        }).join('') : `<p class="app-sidebar-hint">${sfx.ready ? '音效库的子文件夹会列在这里' : ''}</p>`;
      }
      const moodsKey = JSON.stringify([moods, ready && counts.moods, view]);
      if (moodsKey !== last && !$('.nav-item-input', moodsEl)) {
        last = moodsKey;
        moodsEl.innerHTML = moods.length ? moods.map((m) => `<a class="nav-item${view.type === 'mood' && view.id === m.id ? ' is-active' : ''}" `
          + `data-mood="${esc(m.id)}" role="button" tabindex="0" title="双击改名，右键更多"><i class="mood-dot mood-dot-${m.color}"></i>`
          + `<span class="nav-item-label">${esc(m.name)}</span><span class="nav-item-count">${ready ? counts.moods[m.id] || 0 : ''}</span></a>`).join('')
          : '<p class="app-sidebar-hint">点右上角的 + 新建一个情绪，再把歌拖上来</p>';
      }
      const foot = mode === 'music' ? ready && `${total} 首 · ${hours} 小时` : sfx.ready && sfx.total && `${sfx.total} 个音效`;
      $('.app-sidebar-total', el).textContent = foot || '';
    },
    focusSearch() {
      input.focus();
      input.select();
    },
    clearSearch,
    /** 新建情绪：情绪列表末尾出一个输入框，颜色按顺序轮下一个。 */
    newMood() {
      const hint = $('.app-sidebar-hint', moodsEl);
      inlineInput(nextColor, '', (box) => {
        hint?.remove();
        moodsEl.append(box);
        return () => {
          last = null;
          on.refresh();
        };
      }, on.createMood);
    },
    /** 给情绪改名：那一项原地变成输入框。 */
    renameMood(id) {
      const item = moodsEl.querySelector(`[data-mood="${CSS.escape(id)}"]`);
      if (!item) return;
      const dot = item.querySelector('.mood-dot').className.match(/mood-dot-(\d)/)[1];
      inlineInput(dot, item.querySelector('.nav-item-label').textContent, (box) => {
        item.replaceWith(box);
        return () => {
          last = null;
          on.refresh();
        };
      }, (name) => on.renameMood(id, name));
    },
  };
  return api;
}
