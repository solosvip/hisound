/* 新页面的入口：搭骨架、读曲库，把状态交给左边栏、顶栏、列表去画（规格-01，工单-005）。
   音乐的列表和音效的空页面各占一块，切换时只换显示哪一块，切回来列表还停在原来滚到的地方。 */
import { $, $$ } from './dom.js';
import { loadLibrary, OFFLINE, whenOffline } from './api.js';
import { getPref, setPref } from './prefs.js';
import { indexDigits, visibleSongs } from './library.js';
import { initList, showEmpty, showError, showSkeleton, showSongs, warnAbove } from './list.js';
import { MODES, mountSidebar } from './sidebar.js';
import { mountTopbar } from './topbar.js';

const savedMode = getPref('mode');
const S = {
  mode: MODES.some((m) => m.mode === savedMode) ? savedMode : MODES[0].mode,
  status: 'loading',                                              // loading 读曲库中、ready 读到了、error 读不到
  error: '', songs: [], hours: 0, query: '',
  shown: [],                                                      // 当前列表里显示的歌（搜索后的，带序号）
};

$('#app').innerHTML = `<aside class="app-sidebar"></aside>
  <section class="app-main"><header class="app-topbar"></header>
    <div class="song-list" id="list" data-for="music" role="tabpanel" aria-label="音乐"></div>
    <div class="app-panel" id="sfx" data-for="sfx" role="tabpanel" aria-label="音效"></div></section>`;
const list = $('#list'), sfx = $('#sfx');
initList(list, { onRetry: load });
showEmpty(sfx, '音效库还没做', '以后给视频配的音效会放在这里，和音乐分开管理。');
const sidebar = mountSidebar($('.app-sidebar'), {
  onMode(mode) {
    S.mode = mode;
    setPref('mode', mode);
    paintFrame();
  },
  onQuery(q) {
    S.query = q;
    paintList();
    list.scrollTop = 0;
  },
});
const topbar = mountTopbar($('.app-topbar'), [list, sfx]);

/** 列表以外的部分：显示哪一块、左边栏、顶栏。 */
function paintFrame() {
  $$('[data-for]').forEach((part) => { part.hidden = part.dataset.for !== S.mode; });
  const ready = S.status === 'ready';
  sidebar.paint({ mode: S.mode, total: S.songs.length, hours: S.hours, ready });
  if (S.mode === 'sfx') topbar.paint({ title: '全部音效' });
  else topbar.paint({ title: '全部歌曲', count: ready ? `${S.shown.length} 首` : '' });
}

/** 列表（顺带刷新列表以外的部分，首数跟着变）。 */
function paintList() {
  S.shown = S.status === 'ready' ? visibleSongs(S.songs, { query: S.query }) : [];
  if (S.status === 'loading') showSkeleton(list);
  else if (S.status === 'error') showError(list, S.error);
  else if (!S.songs.length) showEmpty(list, '曲库里还没有歌', '把识别好的歌放进曲库文件夹，再刷新这一页。');
  else if (!S.shown.length) showEmpty(list, '没有找到', `歌名和歌手里都没有「${S.query.trim()}」，换个词搜搜看。`);
  else showSongs(list, S.shown);
  paintFrame();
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
  paintList();
}

// 页面开着时服务关了：列表留着，上面说一句，点「重试」重新读曲库
whenOffline(() => {
  if (S.status === 'ready') warnAbove(list, OFFLINE);
});

document.addEventListener('keydown', (e) => {                    // 在音乐里：⌘F 或 / 跳到搜索框，Esc 清空搜索
  if (S.mode !== 'music') return;
  const typing = /^(INPUT|TEXTAREA)$/.test(document.activeElement?.tagName);
  if ((e.metaKey && e.key === 'f') || (e.key === '/' && !typing)) {
    e.preventDefault();
    sidebar.focusSearch();
  } else if (e.key === 'Escape' && S.query) sidebar.clearSearch();
});

paintFrame();
load();
