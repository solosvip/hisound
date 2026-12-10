/* 音效页（规格-04、规格-06、工单-021）：读音效库，管音效页自己的状态（看哪个大类、小类，搜什么，怎么排），画列表、空页面、读的进度、右键菜单。
   一行一行的样子和动作和歌的列表是同一个零件（list.js），只是没有比较区。
   星标、试听、在访达中显示、提示条和整页共用，由入口通过 on 接上。 */
import { loadSfx } from './api.js';
import { getPref, setPref } from './prefs.js';
import { categoryTree, counts, effectItem, indexDigits, INBOX, SFX_SORTS, sfxDurationLabel, visibleSongs } from './library.js';
import { mountList } from './list.js';
import { sfxRowHtml } from './rows.js';
import { openMenu } from './menu.js';
import { toast } from './toast.js';

const READING_POLL = 500;                                  // 读得久时隔多久（毫秒）再问一次进度

/** on：{ hoverOn(), stars() 星标表, star(ids, on), reveal(ids), remove(ids) 永久删除, play(id, t), stop(), leave(), changed() 左边栏、顶栏要跟着重画 }。 */
export function mountSfx(el, on) {
  const S = {
    status: 'idle',                                         // idle 还没读、loading 读音效库中、reading 第一次读得久（有进度）、ready 读到了、error 读不到
    error: '', folder: '', exists: true, effects: [], byId: new Map(),
    lib: { order: {}, inbox: INBOX }, progress: { done: 0, total: 0 },   // 服务给的分类表；读得久时读到哪了
    view: { type: 'all' }, query: '',
    sort: getPref('sfxSort') in SFX_SORTS ? getPref('sfxSort') : 'artist',   // 没选过就按分类排（规格-06）
    shown: [],
  };

  const list = mountList(el, {
    hoverOn: on.hoverOn,
    play: on.play,
    stop: on.stop,
    leave: on.leave,
    act: (act, ids) => ({ star: () => on.star(ids, !(ids[0] in on.stars())), finder: () => on.reveal(ids), delete: () => on.remove(ids) })[act]?.(),
    menu(ids, x, y) {
      const allStarred = ids.every((id) => id in on.stars());
      openMenu(x, y, [{ label: allStarred ? '取消星标' : '加星标', onSelect: () => on.star(ids, !allStarred) },
        { label: '在访达中显示', onSelect: () => on.reveal(ids) }, '-',
        { label: ids.length > 1 ? `永久删除这 ${ids.length} 个…` : '永久删除…', danger: true, onSelect: () => on.remove(ids) }]);
    },
    retry: () => load(),
  }, { html: sfxRowHtml, time: sfxDurationLabel, many: (n) => `${n} 个音效` });

  let again = 0;                                           // 读得久时，过一会儿再问一次进度
  const title = () => (S.view.type === 'category' ? [S.view.id, S.view.sub].filter(Boolean).join(' · ') : { star: '星标' }[S.view.type] || '全部音效');
  const inLibrary = (view) => S.effects.some((fx) => fx.category === view.id && (!view.sub || fx.sub === view.sub));

  function emptyText() {
    if (!S.exists) return ['还没有音效库', `新建文件夹「${S.folder}」，把音效放进去（按大类、小类分好文件夹），再切回这里。`];
    if (!S.effects.length) return ['音效库里还没有音效', `把音效文件放进「${S.folder}」，按大类、小类分好文件夹，再切回这里。`];
    if (S.query.trim()) return ['没有找到', `${title()}里，音效名、分类和文件夹都没有「${S.query.trim()}」，换个词搜搜看。`];
    return ['还没有星标的音效', '点每个音效右边的星星，常用的先收在这里。'];
  }

  /** 列表。opts.moved：刚改了星标的音效，给了就让各个滑到新位置。 */
  function paint(opts) {
    if (S.view.type === 'category' && !inLibrary(S.view)) {                // 那个小类没了退到大类，大类也没了回到全部
      S.view = inLibrary({ id: S.view.id }) ? { type: 'category', id: S.view.id } : { type: 'all' };
    }
    S.shown = S.status === 'ready' ? visibleSongs(S.effects, { view: S.view, query: S.query, sort: S.sort, stars: on.stars(), sorts: SFX_SORTS }) : [];
    if (S.status === 'loading') list.showSkeleton();
    else if (S.status === 'reading') list.showReading(S.progress.done, S.progress.total);
    else if (S.status === 'error') list.showError(S.error);
    else if (S.status === 'ready' && !S.shown.length) list.showEmpty(...emptyText());
    else if (S.status === 'ready') list.showSongs(S.shown, (fx) => ({ starred: fx.id in on.stars(), compared: false }), opts);
    on.changed();
  }

  /** 读音效库：头一回出骨架；以后每次切回来悄悄再读一遍（新放进去的音效马上出现），读不到就说一句，列表留着。
      服务说还在读（第一次读几千个，工单-028）：先显示读到哪了，过半秒再问；fresh：换了音效库，旧的列表不留。 */
  async function load({ fresh = false } = {}) {
    clearTimeout(again);
    const quiet = S.status === 'ready' && !fresh;
    if (!quiet && S.status !== 'reading') {
      S.status = 'loading';
      paint();
    }
    try {
      const lib = await loadSfx();
      S.folder = lib.folder;
      S.exists = lib.exists;
      S.lib = { order: lib.order || {}, inbox: lib.inbox || INBOX };
      if (lib.reading) {
        if (!quiet) {
          S.status = 'reading';
          S.progress = lib.reading;
          paint();
        }
        again = setTimeout(() => load({ fresh }), READING_POLL);
        return;
      }
      S.effects = lib.effects.map((fx) => effectItem(fx, S.lib));
      S.byId = new Map(S.effects.map((fx) => [fx.id, fx]));
      S.status = 'ready';
    } catch (e) {
      if (quiet) return toast(e.message, { error: true });
      S.status = 'error';
      S.error = e.message;
    }
    el.style.setProperty('--list-item-index-digits', indexDigits(S.effects.length));
    paint();
  }

  return {
    load,
    paint,
    paintPlayback: list.paintPlayback,
    popButtons: list.popButtons,
    selected: list.selected,
    clearSelection: list.clearSelection,
    /** 服务关了：列表留着，上面说一句。 */
    warnAbove(message) { if (S.status === 'ready') list.warnAbove(message); },
    effect: (id) => S.byId.get(id),
    get query() { return S.query; },
    setQuery(q) {
      S.query = q;
      paint();
      el.scrollTop = 0;
    },
    setView(view) {
      S.view = view;
      paint();
      el.scrollTop = 0;
    },
    setSort(key) {
      S.sort = key;
      setPref('sfxSort', key);
      paint();
    },
    /** 给左边栏和顶栏的。 */
    looks() {
      const ready = S.status === 'ready', n = counts(S.effects, on.stars());
      return {
        sidebar: { view: S.view, counts: { all: n.all, star: n.star }, categories: categoryTree(S.effects, S.lib), ready, total: S.effects.length },
        topbar: { title: title(), count: ready && S.effects.length ? `${S.shown.length} 个` : '', sort: S.sort },
      };
    },
  };
}
