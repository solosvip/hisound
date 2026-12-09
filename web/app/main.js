/* 新页面的入口：搭骨架、读曲库，把状态交给左边栏、顶栏、列表去画（规格-01，工单-005）。
   音乐的列表和音效的空页面各占一块，切换时只换显示哪一块，切回来列表还停在原来滚到的地方。 */
import { $ } from './dom.js';
import { loadLibrary } from './api.js';
import { getPref, setPref } from './prefs.js';
import { indexDigits, visibleSongs } from './library.js';
import { initList, showEmpty, showError, showSkeleton, showSongs } from './list.js';
import { mountSidebar } from './sidebar.js';
import { mountTopbar } from './topbar.js';

const S = { mode: getPref('mode') === 'sfx' ? 'sfx' : 'music', status: 'loading', error: '', songs: [], hours: 0, query: '' };

$('#app').innerHTML = `<aside class="app-sidebar"></aside>
  <section class="app-main"><header class="app-topbar"></header>
    <div class="song-list" id="list" data-for="music"></div>
    <div class="app-panel" id="sfx" data-for="sfx"></div></section>`;
const list = $('#list'), sfx = $('#sfx');
initList(list);
showEmpty(sfx, '音效库还没做', '以后给视频配的音效会放在这里，和音乐分开管理。');
const sidebar = mountSidebar($('.app-sidebar'), {
  onMode(mode) {
    S.mode = mode;
    setPref('mode', mode);
    paint();
  },
  onQuery(q) {
    S.query = q;
    paintList();
    list.scrollTop = 0;
  },
});
const topbar = mountTopbar($('.app-topbar'), [list, sfx]);

function paint() {
  list.hidden = S.mode !== 'music';
  sfx.hidden = S.mode !== 'sfx';
  sidebar.paint({ mode: S.mode, total: S.songs.length, hours: S.hours, ready: S.status === 'ready' });
  paintTopbar();
}

function paintTopbar() {
  const lined = (S.mode === 'music' ? list : sfx).scrollTop > 0;
  if (S.mode === 'sfx') return topbar.paint({ title: '全部音效', lined });
  const count = S.status === 'ready' ? `${visibleSongs(S.songs, { query: S.query }).length} 首` : '';
  topbar.paint({ title: '全部歌曲', count, lined });
}

function paintList() {
  paintTopbar();
  if (S.status === 'loading') return showSkeleton(list);
  if (S.status === 'error') return showError(list, S.error, load);
  if (!S.songs.length) return showEmpty(list, '曲库里还没有歌', '把识别好的歌放进曲库文件夹，再刷新这一页。');
  const shown = visibleSongs(S.songs, { query: S.query });
  if (!shown.length) return showEmpty(list, '没有找到', `歌名和歌手里都没有「${S.query.trim()}」，换个词搜搜看。`);
  showSongs(list, shown);
}

async function load() {
  S.status = 'loading';
  paintList();
  try {
    const lib = await loadLibrary();
    S.songs = lib.songs;
    S.hours = lib.hours;
    S.status = 'ready';
  } catch (e) {
    S.status = 'error';
    S.error = e.message;
  }
  list.style.setProperty('--list-item-index-digits', indexDigits(S.songs.length));   // 序号那一列的宽，按曲库总首数定
  paint();
  paintList();
}

document.addEventListener('keydown', (e) => {                    // ⌘F 或 / 跳到搜索框（在音乐里）
  const typing = /^(INPUT|TEXTAREA)$/.test(document.activeElement?.tagName);
  if (S.mode === 'music' && ((e.metaKey && e.key === 'f') || (e.key === '/' && !typing))) {
    e.preventDefault();
    sidebar.focusSearch();
  }
});

paint();
load();
