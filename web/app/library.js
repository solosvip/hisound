/* 列表的算法：给定曲库里的歌和当前的看法（搜索词），算出显示哪些、什么顺序、各自的序号，以及每首要显示的文字。
   不碰页面，单独可测（规格-01「测试」）。 */
const collator = new Intl.Collator('zh-CN', { numeric: true, sensitivity: 'base' });
const pad = (n) => String(n).padStart(2, '0');

/** 搜索：歌名或歌手里含这个词就算（不分大小写，前后空格不算）。空词什么都算。 */
export function matches(song, query) {
  const q = query.trim().toLocaleLowerCase();
  return !q || `${song.title}\n${song.artist}`.toLocaleLowerCase().includes(q);
}

/** 要显示的歌：按搜索词筛，最近入库的在前，同一时刻入库的按歌名；每首带上序号 index（在这个列表里从 1 数起，
    换视图、搜索都重新数）。返回的是新对象，不改动传进来的歌。 */
export function visibleSongs(songs, { query = '' } = {}) {
  return songs.filter((s) => matches(s, query))
    .sort((a, b) => b.added - a.added || collator.compare(a.title, b.title))
    .map((s, i) => ({ ...s, index: i + 1 }));
}

/** 序号那一列按几位数算宽：曲库总首数的位数，至少两位。换列表、搜索时不变，封面不会左右跳。 */
export const indexDigits = (total) => Math.max(2, String(Math.max(0, Math.floor(total))).length);

/** 时长：3:05；一小时以上 1:02:05。 */
export function durationLabel(sec) {
  const s = Math.max(0, Math.floor(sec));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = pad(s % 60);
  return h ? `${h}:${pad(m)}:${r}` : `${m}:${r}`;
}

/** 入库日期，放得进 40 宽的那一列：今天、昨天；今年的写「月-日」；更早的只写年份。added 是秒。 */
export function addedLabel(added, now = new Date()) {
  const d = new Date(added * 1000);
  const day = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const daysAgo = Math.round((day(now) - day(d)) / 86400000);
  if (daysAgo === 0) return '今天';
  if (daysAgo === 1) return '昨天';
  if (d.getFullYear() === now.getFullYear()) return `${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  return String(d.getFullYear());
}

/** 入库日期的完整写法（鼠标停上去看）：2026-12-08 入库。 */
export function addedTitle(added) {
  const d = new Date(added * 1000);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} 入库`;
}
