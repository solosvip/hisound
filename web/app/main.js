/* 新页面的入口：搭骨架、读曲库，管着页面的状态（看哪一类、搜什么、怎么排、谁在放），把它交给左边栏、顶栏、列表、比较区去画；
   页面上的动作（星标、情绪、比较、删除、改详情、添加音乐）在这里接到服务上。音效页自己的状态在 sfx-page.js。规格-01～04。 */
import { $, $$ } from './dom.js';
import { deleteSongs, loadLibrary, moodAction, OFFLINE, reveal, setStars, whenOffline } from './api.js';
import { getPref, setPref } from './prefs.js';
import { counts, durationLabel, indexDigits, RECENT_DAYS, SORTS, sfxDurationLabel, visibleSongs } from './library.js';
import * as player from './player.js';
import { mountList } from './list.js';
import { mountCompare } from './compare.js';
import { MODES, mountSidebar } from './sidebar.js';
import { mountTopbar } from './topbar.js';
import { mountToast, moveToast, toast } from './toast.js';
import { mountTimeTip } from './timetip.js';
import { openMenu } from './menu.js';
import { confirmDialog } from './dialog.js';
import { openDetails } from './details.js';
import { openImport } from './import-dialog.js';
import { mountImportDrop } from './import-drop.js';
import { mountSfx } from './sfx-page.js';
import { openSettings, sfxFolderChosen } from './settings.js';
import { inApp } from './native.js';

const pref = (name, ok, fallback) => (ok(getPref(name)) ? getPref(name) : fallback);
const S = {
  mode: pref('mode', (v) => MODES.some((m) => m.mode === v), MODES[0].mode),
  status: 'loading',                                              // loading 读曲库中、ready 读到了、error 读不到
  error: '', songs: [], byId: new Map(), stars: {}, moods: [], moodColor: 1, hours: 0, now: new Date(),
  view: { type: 'all' }, query: '',
  sort: pref('sort', (v) => v in SORTS, 'date'),
  hover: getPref('hover', true) !== false,
  volume: pref('volume', (v) => typeof v === 'number' && v >= 0 && v <= 1, 0.7),
  shown: [],                                                      // 当前列表里显示的歌（带序号）
  owner: null,                                                    // 谁在放：list 列表（悬停、点波形）、cmp 比较区或 sfx 音效页
};
const moodOf = (id) => S.moods.find((m) => m.id === id);
const songCount = (n) => (n > 1 ? `${n} 首歌` : '');

$('#app').innerHTML = `<aside class="app-sidebar"></aside>
  <section class="app-main"><header class="app-topbar"></header>
    <div class="song-list" id="list" data-for="music" role="tabpanel" aria-label="音乐"></div>
    <div class="song-list" id="sfx" data-for="sfx" role="tabpanel" aria-label="音效"></div>
    <footer class="compare-dock" id="dock" data-for="music" aria-label="比较区"></footer>
    <footer class="app-foot" id="sfx-foot" data-for="sfx"></footer></section>`;
document.body.classList.toggle('no-hover-play', !S.hover);

/* ---------- 各块 ---------- */
const list = mountList($('#list'), {
  hoverOn: () => S.hover,
  play: (id, t) => {
    S.owner = 'list';
    player.play(id, t);
  },
  stop: () => player.stop(),
  leave: () => { if (S.owner === 'list') player.stop(); },
  act: (act, ids) => ({ star: () => star(ids, !(ids[0] in S.stars)), finder: () => revealSongs(ids), cmp: () => toggleCompare(ids),
    delete: () => removeSongs(ids) })[act]?.(),
  menu: songMenu,
  retry: load,
});
const compare = mountCompare($('#dock'), {
  songOf: (id) => S.byId.get(id),
  play: (id, t) => {
    S.owner = 'cmp';
    player.play(id, t);
  },
  pause: () => player.pause(),
  changed: (ids) => {
    setPref('compare', ids);
    S.shown.forEach((s) => list.paintButton(s.id, 'cmp', ids.includes(s.id)));
  },
  folded: (folded) => setPref('compareFolded', folded),
}, { ids: pref('compare', Array.isArray, []), folded: getPref('compareFolded', false) === true });
const sfx = mountSfx($('#sfx'), {
  hoverOn: () => S.hover,
  stars: () => S.stars,
  star: (ids, on) => star(ids, on, 'sfx'),
  reveal: (ids) => revealSongs(ids),
  remove: (ids) => removeEffects(ids),
  play: (id, t) => {
    S.owner = 'sfx';
    player.play(id, t);
  },
  stop: () => player.stop(),
  leave: () => { if (S.owner === 'sfx') player.stop(); },
  changed: () => paintFrame(),
});
mountToast($('#dock'));
const itemId = (el) => el.dataset.id || el.closest('.list-item')?.dataset.id;
mountTimeTip((el) => (S.byId.get(itemId(el)) || sfx.effect(itemId(el)))?.dur || 0,
  (el) => (el.closest('.sfx-item') ? sfxDurationLabel : durationLabel));

const sidebar = mountSidebar($('.app-sidebar'), {
  mode(mode) {
    if (mode === S.mode) return;
    S.mode = mode;
    setPref('mode', mode);
    player.stop();                                           // 切到另一边，正在试听的停下
    moveToast($(mode === 'sfx' ? '#sfx-foot' : '#dock'));
    paintFrame();
    if (mode === 'sfx') sfx.load();                          // 每次切过来都重读一遍，新放进音效库的马上出现
  },
  query(q) {
    if (S.mode === 'sfx') return sfx.setQuery(q);
    S.query = q;
    paintList();
    $('#list').scrollTop = 0;
  },
  view(view) {
    if (S.mode === 'sfx') return sfx.setView(view);
    S.view = view;
    paintList();
    $('#list').scrollTop = 0;
  },
  async createMood(name) {
    const res = await changeMoods('create', { name });
    if (res) toast(`新建了情绪「${res.mood.name}」，把歌拖上去试试`);
    return !!res;
  },
  renameMood: async (id, name) => !!(await changeMoods('rename', { mood: id, name })),
  moodMenu: (id, x, y) => openMenu(x, y, [{ label: '改名', onSelect: () => sidebar.renameMood(id) }, '-',
    { label: '删除情绪…', danger: true, onSelect: () => removeMood(id) }]),
  dropOnMood: (id, ids) => putInMood(id, ids, true),
  refresh: () => paintFrame(),
  settings: inApp ? openSettings : undefined,
});
if (inApp) window.addEventListener('hisound:settings', openSettings);     // App 菜单「hiSound › 设置…」（⌘,）
if (inApp) window.addEventListener('hisound:sfx-library', async (e) => {  // 设置框里换了音效库（工单-029）：App 选好文件夹交回来
  if (await sfxFolderChosen(e.detail)) sfx.load({ fresh: true });
});
const topbar = mountTopbar($('.app-topbar'), [$('#list'), $('#sfx')], {
  add: () => importing(),
  sort(key) {
    if (S.mode === 'sfx') return sfx.setSort(key);
    S.sort = key;
    setPref('sort', key);
    paintList();
  },
  hover(on) {
    S.hover = on;
    setPref('hover', on);
    document.body.classList.toggle('no-hover-play', !on);
    toast(on ? '悬停试听已打开：鼠标移到哪首就从头放哪首' : '悬停试听已关闭：点封面上的播放键再听');
    paintFrame();
  },
  volume(v) {
    S.volume = v;
    player.setVolume(v);
    setPref('volume', v);
  },
});
player.setVolume(S.volume);
player.onChange((st) => {
  if (!st.id) S.owner = null;
  list.paintPlayback(S.owner === 'list' ? st : { id: null });
  sfx.paintPlayback(S.owner === 'sfx' ? st : { id: null });
  compare.paint(st, S.owner === 'cmp');
});
player.onError((message) => toast(message, { error: true }));

/* ---------- 画 ---------- */
function viewTitle() {
  if (S.view.type === 'mood') return moodOf(S.view.id)?.name || '全部歌曲';
  return { star: '星标', recent: '最近添加' }[S.view.type] || '全部歌曲';
}

function emptyText() {
  if (!S.songs.length) return ['曲库里还没有歌', '把识别好的歌放进曲库文件夹，再刷新这一页。'];
  if (S.query.trim()) return ['没有找到', `${viewTitle()}里，歌名和歌手都没有「${S.query.trim()}」，换个词搜搜看。`];
  if (S.view.type === 'star') return ['还没有星标的歌', '点每首右边的星星，把候选先收在这里。'];
  if (S.view.type === 'recent') return [`最近 ${RECENT_DAYS} 天没有新歌`, '新识别入库的歌会先出现在这里。'];
  const name = viewTitle();
  return [`「${name}」里还没有歌`, `把歌拖到左边的「${name}」上，就会出现在这里。`];
}

/** 列表以外的部分：显示哪一块、左边栏、顶栏。 */
function paintFrame() {
  $$('[data-for]').forEach((part) => { part.hidden = part.dataset.for !== S.mode; });
  const ready = S.status === 'ready', fxLooks = sfx.looks();
  sidebar.paint({ mode: S.mode, view: S.view, counts: counts(S.songs, S.stars, S.now), moods: S.moods, moodColor: S.moodColor, ready,
    total: S.songs.length, hours: S.hours, sfx: fxLooks.sidebar, query: S.mode === 'sfx' ? sfx.query : S.query });
  const look = { hover: S.hover, volume: S.volume, mode: S.mode };
  if (S.mode === 'sfx') topbar.paint({ ...fxLooks.topbar, ...look });
  else topbar.paint({ title: viewTitle(), count: ready ? `${S.shown.length} 首` : '', sort: S.sort, ...look });
}

/** 列表（顺带刷新列表以外的部分，首数跟着变）。opts.moved：刚改了星标的歌，给了就让各首滑到新位置。 */
function paintList(opts) {
  if (S.view.type === 'mood' && !moodOf(S.view.id)) S.view = { type: 'all' };     // 看着的情绪被删了，回到全部
  S.shown = S.status === 'ready' ? visibleSongs(S.songs, { view: S.view, query: S.query, sort: S.sort, stars: S.stars, now: S.now }) : [];
  if (S.status === 'loading') list.showSkeleton();
  else if (S.status === 'error') list.showError(S.error);
  else if (!S.shown.length) list.showEmpty(...emptyText());
  else list.showSongs(S.shown, (s) => ({ moodOf, starred: s.id in S.stars, compared: compare.has(s.id) }), opts);
  paintFrame();
}

/** 读曲库。quiet：已经有列表时悄悄换（加了新歌以后），不闪骨架；读不到就说一句，列表留着。 */
async function load({ quiet = false } = {}) {
  if (!quiet) {
    S.status = 'loading';
    paintList();
  }
  try {
    const lib = await loadLibrary();
    S.songs = lib.songs.map((s) => ({ ...s, moods: s.moods || [] }));
    S.byId = new Map(S.songs.map((s) => [s.id, s]));
    S.stars = lib.stars || {};
    S.moods = lib.moods || [];
    S.moodColor = lib.nextMoodColor || 1;
    S.hours = lib.hours;
    S.coverPool = Boolean(lib.coverPool);
    S.now = new Date();
    S.status = 'ready';
  } catch (e) {
    if (quiet) return toast(e.message, { error: true });
    S.status = 'error';
    S.error = e.message;
  }
  $('#list').style.setProperty('--list-item-index-digits', indexDigits(S.songs.length));   // 序号那一列的宽，按曲库总首数定
  paintList();
  sfx.paint();                                               // 星标表是跟曲库一起来的：开页面就在音效页时，音效可能先到，这里补上星标
  compare.refresh();
}

/* ---------- 动作 ---------- */
/** where：music 音乐列表、sfx 音效页（星标表两边共用）。 */
async function star(ids, on, where = 'music') {
  try {
    S.stars = await setStars(ids, on);
  } catch (e) {
    return toast(e.message, { error: true });
  }
  const page = where === 'sfx' ? sfx : { paint: paintList, popButtons: list.popButtons };
  page.paint({ moved: ids });                                // 加了星标的排在最前面，换了位置的格子像翻牌一样滚过去（工单-014、015）
  page.popButtons(ids, 'star');
}

function revealSongs(ids) {
  reveal(ids).catch((e) => toast(e.message, { error: true }));
}

/** 这几首都在比较区里就移出来，不然放进去。 */
function toggleCompare(ids) {
  if (ids.every((id) => compare.has(id))) return toast(compare.remove(ids));
  const { ok, message } = compare.add(ids);
  toast(message, { error: !ok });
}

/** 情绪的动作做成了，就用服务回来的全部情绪和归属换掉页面上的；没做成说一句原因，回 null。 */
async function changeMoods(action, args) {
  try {
    const res = await moodAction(action, args);
    S.moods = res.moods;
    S.moodColor = res.nextColor;
    S.songs.forEach((s) => { s.moods = res.songs[s.id] || []; });
    paintList();
    return res;
  } catch (e) {
    toast(e.message, { error: true });
    return null;
  }
}

async function putInMood(id, ids, on) {
  const name = moodOf(id)?.name, first = S.byId.get(ids[0])?.title;
  if (!(await changeMoods(on ? 'put' : 'take', { mood: id, ids }))) return;
  const who = songCount(ids.length) || `「${first}」`;
  toast(on ? `${who}放进了「${name}」` : `${who}从「${name}」里拿出来了`);
}

async function removeMood(id) {
  const mood = moodOf(id), n = counts(S.songs).moods[id] || 0;
  if (!mood || !(await confirmDialog({ title: `删除情绪「${mood.name}」？`, confirm: '删除情绪',
    detail: n ? `里面的 ${n} 首歌不会被删，只是不再归在这个情绪里。` : '这个情绪里还没有歌。' }))) return;
  if (await changeMoods('remove', { mood: id })) toast(`删掉了情绪「${mood.name}」`);
}

async function removeSongs(ids) {
  const songs = ids.map((id) => S.byId.get(id)).filter(Boolean);
  if (!songs.length) return;
  const title = songs.length > 1 ? `永久删除这 ${songs.length} 首？` : `永久删除「${songs[0].title}」？`;
  if (!(await confirmDialog({ title, detail: '音频、封面和详情会从磁盘上删掉，不进废纸篓，找不回来。', confirm: '永久删除' }))) return;
  if (ids.includes(player.state().id)) player.stop();
  let res;
  try {
    res = await deleteSongs(songs.map((s) => s.id));
  } catch (e) {
    return toast(e.message, { error: true });
  }
  const gone = new Set(res.deleted);
  S.songs = S.songs.filter((s) => !gone.has(s.id));
  S.byId = new Map(S.songs.map((s) => [s.id, s]));
  gone.forEach((id) => delete S.stars[id]);
  compare.refresh();
  paintList();
  const notes = Object.values(res.notes || {});
  if (notes.length) toast(notes.join('；'), { error: true });
  else toast(gone.size > 1 ? `已永久删除 ${gone.size} 首` : `已永久删除「${songs[0].title}」`);
}

/** 永久删除音效（工单-004：维护者定音乐和音效都能删）：先问一句，删掉音效库里的文件，再悄悄重读音效库。 */
async function removeEffects(ids) {
  const effects = ids.map((id) => sfx.effect(id)).filter(Boolean);
  if (!effects.length) return;
  const title = effects.length > 1 ? `永久删除这 ${effects.length} 个音效？` : `永久删除「${effects[0].name}」？`;
  if (!(await confirmDialog({ title, detail: '音效文件会从磁盘上删掉，不进废纸篓，找不回来。', confirm: '永久删除' }))) return;
  if (ids.includes(player.state().id)) player.stop();
  let res;
  try {
    res = await deleteSongs(effects.map((fx) => fx.id));
  } catch (e) {
    return toast(e.message, { error: true });
  }
  res.deleted.forEach((id) => delete S.stars[id]);
  await sfx.load();
  const notes = Object.values(res.notes || {});
  if (notes.length) toast(notes.join('；'), { error: true });
  else toast(res.deleted.length > 1 ? `已永久删除 ${res.deleted.length} 个音效` : `已永久删除「${effects[0].name}」`);
}

/** 详情框里改好了（或恢复了、换了封面）：换掉页面上这一首，列表、比较区跟着重画。 */
function detailsSaved(fresh, how) {
  const song = S.byId.get(fresh.id);
  if (!song) return;
  Object.assign(song, fresh);
  paintList();
  compare.refresh();
  const said = { restore: `「${song.title}」恢复成了识别时的详情`, cover: `「${song.title}」换好了封面` };
  toast(said[how] || `改好了「${song.title}」`);
}

/** 添加音乐框（规格-03）：顶栏按钮、把音频文件拖进窗口都打开它；加进曲库以后悄悄刷新列表。 */
const importing = () => openImport({ added: songsAdded, volume: () => S.volume });
mountImportDrop({ enabled: () => S.mode === 'music', onFiles: (files) => importing().addFiles(files) });

async function songsAdded(ids) {
  await load({ quiet: true });
  const one = ids.length === 1 && S.byId.get(ids[0]);
  toast(one ? `「${one.title}」加进了曲库` : `加进曲库 ${ids.length} 首`);
}

/** 右键菜单：对这一首（或选中的几首）能做的事。 */
function songMenu(ids, x, y) {
  const allStarred = ids.every((id) => id in S.stars), allCompared = ids.every((id) => compare.has(id)), several = ids.length > 1;
  const items = [{ label: allStarred ? '取消星标' : '加星标', onSelect: () => star(ids, !allStarred) },
    { label: '在访达中显示', onSelect: () => revealSongs(ids) },
    { label: allCompared ? '移出比较区' : '加入比较区', onSelect: () => toggleCompare(ids) }];
  if (!several) items.push({ label: '详情和封面…', onSelect: () => openDetails(S.byId.get(ids[0]), { saved: detailsSaved, pool: S.coverPool }) });
  if (S.moods.length) {
    items.push('-', ...S.moods.map((m) => {
      const inIt = ids.every((id) => S.byId.get(id)?.moods.includes(m.id));
      return { label: m.name, dot: m.color, checked: inIt, onSelect: () => putInMood(m.id, ids, !inIt) };
    }));
  }
  items.push('-', { label: several ? `永久删除这 ${ids.length} 首…` : '永久删除…', danger: true, onSelect: () => removeSongs(ids) });
  openMenu(x, y, items);
}

/* ---------- 键盘 ---------- */
// 两边都有：⌘F 或 / 跳到搜索框；Esc 先清空搜索、再取消选中；⌫ 永久删除选中的。只在音乐里：1～6 切比较区；空格放、停比较区
document.addEventListener('keydown', (e) => {
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
  if ((e.metaKey && e.key === 'f') || (e.key === '/' && !typing)) {
    e.preventDefault();
    return sidebar.focusSearch();
  }
  const music = S.mode === 'music';
  if (e.key === 'Escape') return (music ? S.query : sfx.query) ? sidebar.clearSearch() : (music ? list : sfx).clearSelection();
  if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
  const page = music ? list : sfx;
  if ((e.key === 'Backspace' || e.key === 'Delete') && page.selected().length) {
    e.preventDefault();
    return (music ? removeSongs : removeEffects)(page.selected());
  }
  if (!music) return;
  if (/^[1-6]$/.test(e.key)) return compare.switchTo(+e.key - 1);
  if (e.key === ' ' && !e.target.closest('button, a, [role="button"]') && compare.toggle()) return e.preventDefault();
});

// 页面开着时服务关了：列表留着，上面说一句，点「重试」重新读曲库
whenOffline(() => {
  if (S.status === 'ready') list.warnAbove(OFFLINE);
  sfx.warnAbove(OFFLINE);
});

if (S.mode === 'sfx') moveToast($('#sfx-foot'));
paintFrame();
load();
if (S.mode === 'sfx') sfx.load();
