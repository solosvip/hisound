/* 列表的算法：给定曲库里的歌、星标、当前看的是哪一类（视图）、搜索词和排序，算出显示哪些、什么顺序、各自的序号。
   不碰页面，单独可测（规格-01「测试」）。 */
const collator = new Intl.Collator('zh-CN', { numeric: true, sensitivity: 'base' });
const pad = (n) => String(n).padStart(2, '0');

/** 「最近添加」：入库 30 天以内的歌（维护者 12-09 按推荐定）。 */
export const RECENT_DAYS = 30;
export const isRecent = (song, now = new Date()) => now.getTime() / 1000 - song.added <= RECENT_DAYS * 86400;

/** 排序：名字给菜单用，比较函数给列表用。「最近入库」新的在前；「时长」长的在前；同样的再按歌名。 */
const byTitle = (a, b) => collator.compare(a.title, b.title);
export const SORTS = {
  date: { name: '最近入库', compare: (a, b) => b.added - a.added || byTitle(a, b) },
  title: { name: '歌名', compare: (a, b) => byTitle(a, b) || b.added - a.added },
  artist: { name: '歌手', compare: (a, b) => (!a.artist) - (!b.artist) || collator.compare(a.artist, b.artist) || byTitle(a, b) },  // 没写歌手的排最后
  dur: { name: '时长', compare: (a, b) => b.dur - a.dur || byTitle(a, b) },
};

/** 搜索：歌名或歌手里含这个词就算（不分大小写，前后空格不算）；音效还搜它所在的文件夹（keywords）。空词什么都算。 */
export function matches(song, query) {
  const q = query.trim().toLocaleLowerCase();
  return !q || `${song.title}\n${song.artist}\n${song.keywords || ''}`.toLocaleLowerCase().includes(q);
}

/** 这首在不在这个视图里。view：{ type: 'all' | 'star' | 'recent' | 'mood' | 'category', id（情绪编号、音效的大类）, sub（音效的小类） }；
    stars：{编号: 时间}。 */
export function inView(song, view, stars = {}, now = new Date()) {
  if (view.type === 'star') return song.id in stars;
  if (view.type === 'category') return song.category === view.id && (!view.sub || song.sub === view.sub);
  if (view.type === 'recent') return isRecent(song, now);
  if (view.type === 'mood') return (song.moods || []).includes(view.id);
  return true;
}

/** 要显示的歌：按视图和搜索词筛，按排序排；每首带上序号 index（在这个列表里从 1 数起，换视图、搜索都重新数）。
    加了星标的排在最前面，星标的、其余的各自按选的排序排（维护者 12-09 定：星标的常用，不用往下翻找，工单-014）。
    返回的是新对象，不改动传进来的歌。sorts：排法表（音效换掉「按分类」，见 SFX_SORTS）。 */
export function visibleSongs(songs, { view = { type: 'all' }, query = '', sort = 'date', stars = {}, now = new Date(), sorts = SORTS } = {}) {
  const compare = (sorts[sort] || sorts.date).compare;
  const starredFirst = (a, b) => (b.id in stars) - (a.id in stars);
  return songs.filter((s) => inView(s, view, stars, now) && matches(s, query))
    .sort((a, b) => starredFirst(a, b) || compare(a, b))
    .map((s, i) => ({ ...s, index: i + 1 }));
}

/** 左边栏每一项后面的首数：{ all, star, recent, moods: {情绪编号: 首数} }。星标里已经不在曲库的不算。 */
export function counts(songs, stars = {}, now = new Date()) {
  const moods = {};
  let star = 0, recent = 0;
  for (const s of songs) {
    if (s.id in stars) star++;
    if (isRecent(s, now)) recent++;
    for (const m of s.moods || []) moods[m] = (moods[m] || 0) + 1;
  }
  return { all: songs.length, star, recent, moods };
}

/** 序号那一列按几位数算宽：曲库总首数的位数，至少两位。换列表、搜索时不变，封面不会左右跳。 */
export const indexDigits = (total) => Math.max(2, String(Math.max(0, Math.floor(total))).length);

/** 日期：2026-12-09（本地时间）。seconds 是从 1970 年起的秒数（入库时间）。 */
export function dateLabel(seconds) {
  const d = new Date(seconds * 1000);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** 时长：3:05；一小时以上 1:02:05。 */
export function durationLabel(sec) {
  const s = Math.max(0, Math.floor(sec));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = pad(s % 60);
  return h ? `${h}:${pad(m)}:${r}` : `${m}:${r}`;
}

/* ---------- 音效（规格-04、规格-06）：一个音效当成「一首」交给同一套筛选、排序、序号，名字当歌名、「大类 · 小类」当歌手 ---------- */
export const UNSORTED = '未分类';
export const INBOX = '待整理';

/** 分类的先后：order 是分类表 { 大类: [小类, …] }。表里的按表排；表外的大类排在后面（同一档按名字）；「未分类」「待整理」最后。 */
export function bigRank(order, big, inbox = INBOX) {
  const i = Object.keys(order).indexOf(big);
  return i >= 0 ? i : big === inbox ? 3000 : big === UNSORTED ? 2000 : 1000;
}
const subRank = (order, big, sub) => {
  const i = (order[big] || []).indexOf(sub);
  return i >= 0 ? i : 999;
};

/** 服务给的一个音效 → 列表用的一项。lib：{ order, inbox }（服务给的分类表）。rank：按分类排时的先后。 */
export const effectItem = (fx, { order = {}, inbox = INBOX } = {}) => ({
  ...fx, sub: fx.sub || '', title: fx.name, artist: fx.sub ? `${fx.category} · ${fx.sub}` : fx.category, keywords: fx.path || '',
  rank: bigRank(order, fx.category, inbox) * 1000 + subRank(order, fx.category, fx.sub || ''), hasCover: false, moods: [] });

/** 音效的排法：「分类」按分类表的先后，同一小类里按名字（数字按大小：笑声 2 在笑声 10 前）；别的和歌一样。 */
export const SFX_SORTS = {
  ...SORTS,
  artist: { name: '分类', compare: (a, b) => a.rank - b.rank || collator.compare(a.category, b.category) || collator.compare(a.sub, b.sub) || byTitle(a, b) },
};

/** 音效页排序菜单上的名字（排法和歌一样）。 */
export const SFX_SORT_NAMES = { date: '最近放进来', title: '名字', artist: '分类', dur: '时长' };

/** 左边栏的分类：[{ name, count, inbox, subs: [{ name, count }] }]，大类、小类都按分类表的先后排（见 bigRank）。
    直接放在大类里、没有小类的音效只算进大类的个数。 */
export function categoryTree(effects, { order = {}, inbox = INBOX } = {}) {
  const bigs = new Map();
  for (const fx of effects) {
    const big = bigs.get(fx.category) || { name: fx.category, count: 0, inbox: fx.category === inbox, subs: new Map() };
    big.count++;
    if (fx.sub) big.subs.set(fx.sub, (big.subs.get(fx.sub) || 0) + 1);
    bigs.set(fx.category, big);
  }
  const byName = (a, b) => collator.compare(a.name, b.name);
  return [...bigs.values()].sort((a, b) => bigRank(order, a.name, inbox) - bigRank(order, b.name, inbox) || byName(a, b)).map((big) => ({
    ...big,
    subs: [...big.subs].map(([name, count]) => ({ name, count }))
      .sort((a, b) => subRank(order, big.name, a.name) - subRank(order, big.name, b.name) || byName(a, b)),
  }));
}

/** 音效的时长：一分钟以内到 0.1 秒（0.8 秒、12.4 秒），再长照歌的写法（1:05）。 */
export function sfxDurationLabel(sec) {
  const tenths = Math.round(Math.max(0, sec) * 10) / 10;
  return tenths < 60 ? `${tenths.toFixed(1)} 秒` : durationLabel(Math.max(60, sec));   // 59.96 秒进成 60.0，写「1:00」不写「0:59」
}
