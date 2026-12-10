/* 列表的算法（web/app/library.js）：不碰页面，直接调。 */
import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import { categoryTree, counts, durationLabel, effectItem, INBOX, indexDigits, isRecent, matches, RECENT_DAYS, sfxDurationLabel, SFX_SORTS, SORTS,
  UNSORTED, visibleSongs } from '../../web/app/library.js';

const at = (y, mo, d, h = 12) => new Date(y, mo - 1, d, h).getTime() / 1000;          // 本地时间 → 秒
const song = (title, artist, added, extra = {}) => ({ id: title, title, artist, added, dur: 100, moods: [], ...extra });
const SONGS = [song('夏日汽水', '橘子海岸', at(2026, 12, 1), { dur: 125, moods: ['m1'] }), song('Neon Drift', 'Polar Youth', at(2026, 12, 7), { dur: 192 }),
  song('雾中灯塔', 'Neon Rivers', at(2026, 11, 2), { dur: 261, moods: ['m1', 'm2'] }), song('Alpha', '', at(2026, 12, 7), { dur: 60 }),
  song('晚风', '林间小屋', at(2025, 3, 4), { dur: 168 })];
const NOW = new Date(2026, 11, 9, 10);
const titles = (list) => list.map((s) => s.title);

describe('要显示哪些歌、什么顺序', () => {
  test('默认最近入库的在前，同一时刻入库的按歌名', () => {
    assert.deepEqual(titles(visibleSongs(SONGS)), ['Alpha', 'Neon Drift', '夏日汽水', '雾中灯塔', '晚风']);
  });

  test('四种排序：最近入库、歌名、歌手（没写歌手的排最后）、时长（长的在前）', () => {
    assert.deepEqual(Object.values(SORTS).map((s) => s.name), ['最近入库', '歌名', '歌手', '时长']);
    // 中文排序：中文按拼音在前，英文在后（和浏览器、旧页面一样）
    assert.deepEqual(titles(visibleSongs(SONGS, { sort: 'title' })), ['晚风', '雾中灯塔', '夏日汽水', 'Alpha', 'Neon Drift']);
    assert.deepEqual(titles(visibleSongs(SONGS, { sort: 'artist' })), ['夏日汽水', '晚风', '雾中灯塔', 'Neon Drift', 'Alpha']);
    assert.deepEqual(titles(visibleSongs(SONGS, { sort: 'dur' })), ['雾中灯塔', 'Neon Drift', '晚风', '夏日汽水', 'Alpha']);
    assert.deepEqual(titles(visibleSongs(SONGS, { sort: '不认识' })), titles(visibleSongs(SONGS)), '不认识的排序按最近入库');
  });

  test('视图：星标、最近添加、某个情绪', () => {
    const stars = { 晚风: 1, Alpha: 2, 已经删掉的: 3 };
    assert.deepEqual(titles(visibleSongs(SONGS, { view: { type: 'star' }, stars })), ['Alpha', '晚风']);
    assert.deepEqual(titles(visibleSongs(SONGS, { view: { type: 'recent' }, now: NOW })), ['Alpha', 'Neon Drift', '夏日汽水']);
    assert.deepEqual(titles(visibleSongs(SONGS, { view: { type: 'mood', id: 'm1' } })), ['夏日汽水', '雾中灯塔']);
    assert.deepEqual(titles(visibleSongs(SONGS, { view: { type: 'mood', id: 'm2' } })), ['雾中灯塔']);
  });

  test('加了星标的排在最前面，星标的、其余的各自按选的排序排；全部、最近添加、情绪、搜索里都是', () => {
    const stars = { 晚风: 1, 雾中灯塔: 2, 'Neon Drift': 3 };
    assert.deepEqual(titles(visibleSongs(SONGS, { stars })), ['Neon Drift', '雾中灯塔', '晚风', 'Alpha', '夏日汽水']);
    assert.deepEqual(titles(visibleSongs(SONGS, { stars, sort: 'dur' })), ['雾中灯塔', 'Neon Drift', '晚风', '夏日汽水', 'Alpha']);
    assert.deepEqual(titles(visibleSongs(SONGS, { stars, view: { type: 'recent' }, now: NOW })), ['Neon Drift', 'Alpha', '夏日汽水']);
    assert.deepEqual(titles(visibleSongs(SONGS, { stars, view: { type: 'mood', id: 'm1' } })), ['雾中灯塔', '夏日汽水']);
    assert.deepEqual(titles(visibleSongs(SONGS, { stars, query: 'a' })), ['Neon Drift', 'Alpha']);
    assert.deepEqual(visibleSongs(SONGS, { stars }).map((s) => s.index), [1, 2, 3, 4, 5], '序号从上往下接着数');
  });

  test('序号在算出来的列表里从 1 数起，换视图、搜索后重新数', () => {
    assert.deepEqual(visibleSongs(SONGS).map((s) => s.index), [1, 2, 3, 4, 5]);
    assert.deepEqual(visibleSongs(SONGS, { query: 'neon' }).map((s) => [s.title, s.index]), [['Neon Drift', 1], ['雾中灯塔', 2]]);
    assert.deepEqual(visibleSongs(SONGS, { view: { type: 'mood', id: 'm1' } }).map((s) => s.index), [1, 2]);
  });

  test('不改动传进来的列表', () => {
    const before = titles(SONGS);
    visibleSongs(SONGS, { sort: 'title' });
    assert.deepEqual(titles(SONGS), before);
    assert.equal(SONGS.some((s) => 'index' in s), false, '序号加在新对象上');
  });

  test('搜索歌名或歌手，不分大小写，前后空格不算；在视图里搜', () => {
    assert.deepEqual(titles(visibleSongs(SONGS, { query: '  neon ' })), ['Neon Drift', '雾中灯塔']);
    assert.deepEqual(titles(visibleSongs(SONGS, { query: '林间' })), ['晚风']);
    assert.deepEqual(visibleSongs(SONGS, { query: '没有这个' }), []);
    assert.equal(visibleSongs(SONGS, { query: '   ' }).length, SONGS.length, '只有空格等于没搜');
    assert.deepEqual(titles(visibleSongs(SONGS, { query: 'neon', view: { type: 'mood', id: 'm1' } })), ['雾中灯塔']);
  });

  test('歌名和歌手连起来不算命中（「汽水橘子」不该搜到「夏日汽水 / 橘子海岸」）', () => {
    assert.equal(matches(SONGS[0], '汽水橘子'), false);
    assert.equal(matches(SONGS[0], '汽水'), true);
  });
});

describe('最近添加', () => {
  test('入库 30 天以内算，第 31 天不算', () => {
    assert.equal(RECENT_DAYS, 30);
    const now = new Date(2026, 11, 31, 12);
    assert.equal(isRecent(song('a', '', now.getTime() / 1000 - 30 * 86400), now), true, '正好 30 天');
    assert.equal(isRecent(song('b', '', now.getTime() / 1000 - 30 * 86400 - 1), now), false, '30 天多一秒');
    assert.equal(isRecent(song('c', '', now.getTime() / 1000), now), true);
  });
});

describe('左边栏的首数', () => {
  test('全部、星标（不在曲库的不算）、最近添加、每个情绪', () => {
    assert.deepEqual(counts(SONGS, { 晚风: 1, 已经删掉的: 2 }, NOW), { all: 5, star: 1, recent: 3, moods: { m1: 2, m2: 1 } });
  });
});

describe('序号那一列按几位数算宽', () => {
  test('曲库总首数的位数，至少两位', () => {
    assert.deepEqual([0, 9, 10, 99, 100, 530, 999, 1000].map(indexDigits), [2, 2, 2, 2, 3, 3, 3, 4]);
  });
});

describe('每首显示的文字', () => {
  test('时长', () => {
    assert.deepEqual([0, 5, 65, 185.9, 3599, 3725].map(durationLabel), ['0:00', '0:05', '1:05', '3:05', '59:59', '1:02:05']);
  });
});

describe('音效（规格-04、规格-06）', () => {
  const LIB = { order: { 转场: ['快速嗖', '上升'], 环境: ['城市街道', '水'] }, inbox: INBOX };
  const fx = (name, category, dur, sub = '', path = [category, sub].filter(Boolean).join('/')) => effectItem(
    { id: `fx-${name}`, name, category, sub, path, dur, added: 0, file: `${name}.wav`, size: 1 }, LIB);
  const EFFECTS = [fx('嗖', '转场', 0.8, '快速嗖'), fx('上升', '转场', 3, '上升'), fx('雨声', '环境', 12.4, '水', '环境/水/下雨天'),
    fx('叮', UNSORTED, 1.2), fx('新来的', INBOX, 2), fx('哈哈', '自己加的', 1, '乱七八糟'), fx('车流', '环境', 5, '城市街道'), fx('嗖嗖', '转场', 0.5)];
  const names = (list) => list.map((x) => x.name);
  const show = (opts) => names(visibleSongs(EFFECTS, { view: { type: 'all' }, query: '', sort: 'title', stars: {}, sorts: SFX_SORTS, ...opts }));

  test('第二行写「大类 · 小类」，直接放在大类里的只写大类', () => {
    assert.equal(EFFECTS[0].artist, '转场 · 快速嗖');
    assert.equal(EFFECTS[7].artist, '转场');
  });

  test('点大类看这一类全部，点小类只看这个小类', () => {
    assert.deepEqual(show({ view: { type: 'category', id: '转场' } }), ['上升', '嗖', '嗖嗖']);
    assert.deepEqual(show({ view: { type: 'category', id: '转场', sub: '快速嗖' } }), ['嗖']);
    assert.deepEqual(show({ view: { type: 'star' }, stars: { 'fx-叮': 1 } }), ['叮']);
  });

  test('搜索也搜分类和所在的文件夹', () => {
    assert.deepEqual(show({ query: '环境' }), ['车流', '雨声']);
    assert.deepEqual(show({ query: '城市街道' }), ['车流'], '小类名');
    assert.deepEqual(show({ query: '下雨天' }), ['雨声'], '更深一层的文件夹名');
  });

  test('按分类排：按分类表的先后，表外的在后面，未分类、待整理最后；直接放在大类里的排在这一类的小类后面', () => {
    assert.deepEqual(show({ sort: 'artist' }), ['嗖', '上升', '嗖嗖', '车流', '雨声', '哈哈', '叮', '新来的']);
    assert.deepEqual(show({ sort: 'dur' }), ['雨声', '车流', '上升', '新来的', '叮', '哈哈', '嗖', '嗖嗖'], '按时长排还是长的在前');
  });

  test('左边栏的分类：大类按分类表的先后，小类也是；待整理单独标出来放最后', () => {
    const tree = categoryTree(EFFECTS, LIB);
    assert.deepEqual(tree.map((b) => [b.name, b.count, b.inbox]),
      [['转场', 3, false], ['环境', 2, false], ['自己加的', 1, false], [UNSORTED, 1, false], [INBOX, 1, true]]);
    assert.deepEqual(tree[0].subs, [{ name: '快速嗖', count: 1 }, { name: '上升', count: 1 }], '直接放在大类里的不算小类');
    assert.deepEqual(tree[1].subs.map((x) => x.name), ['城市街道', '水']);
    assert.deepEqual(categoryTree([], LIB), []);
  });

  test('时长：一分钟以内到 0.1 秒，再长照歌的写法', () => {
    assert.deepEqual([0, 0.04, 0.16, 0.8, 12.44, 59.94, 59.96, 65].map(sfxDurationLabel),
      ['0.0 秒', '0.0 秒', '0.2 秒', '0.8 秒', '12.4 秒', '59.9 秒', '1:00', '1:05']);
  });
});
