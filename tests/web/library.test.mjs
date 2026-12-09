/* 列表的算法（web/app/library.js）：不碰页面，直接调。 */
import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import { addedLabel, addedTitle, durationLabel, indexDigits, matches, visibleSongs } from '../../web/app/library.js';

const at = (y, mo, d, h = 12) => new Date(y, mo - 1, d, h).getTime() / 1000;          // 本地时间 → 秒
const song = (title, artist, added) => ({ id: title, title, artist, added, dur: 100 });
const SONGS = [song('夏日汽水', '橘子海岸', at(2026, 12, 1)), song('Neon Drift', 'Polar Youth', at(2026, 12, 7)),
  song('雾中灯塔', 'Neon Rivers', at(2026, 11, 2)), song('Alpha', '', at(2026, 12, 7)), song('晚风', '林间小屋', at(2025, 3, 4))];

describe('要显示哪些歌、什么顺序', () => {
  test('最近入库的在前，同一时刻入库的按歌名', () => {
    assert.deepEqual(visibleSongs(SONGS).map((s) => s.title), ['Alpha', 'Neon Drift', '夏日汽水', '雾中灯塔', '晚风']);
  });

  test('序号在算出来的列表里从 1 数起，搜索后重新数', () => {
    assert.deepEqual(visibleSongs(SONGS).map((s) => s.index), [1, 2, 3, 4, 5]);
    assert.deepEqual(visibleSongs(SONGS, { query: 'neon' }).map((s) => [s.title, s.index]), [['Neon Drift', 1], ['雾中灯塔', 2]]);
  });

  test('不改动传进来的列表', () => {
    const before = SONGS.map((s) => s.title);
    visibleSongs(SONGS);
    assert.deepEqual(SONGS.map((s) => s.title), before);
    assert.equal(SONGS.some((s) => 'index' in s), false, '序号加在新对象上');
  });

  test('搜索歌名或歌手，不分大小写，前后空格不算', () => {
    assert.deepEqual(visibleSongs(SONGS, { query: '  neon ' }).map((s) => s.title), ['Neon Drift', '雾中灯塔']);
    assert.deepEqual(visibleSongs(SONGS, { query: '林间' }).map((s) => s.title), ['晚风']);
    assert.deepEqual(visibleSongs(SONGS, { query: '没有这个' }), []);
    assert.equal(visibleSongs(SONGS, { query: '   ' }).length, SONGS.length, '只有空格等于没搜');
  });

  test('歌名和歌手连起来不算命中（「汽水橘子」不该搜到「夏日汽水 / 橘子海岸」）', () => {
    assert.equal(matches(SONGS[0], '汽水橘子'), false);
    assert.equal(matches(SONGS[0], '汽水'), true);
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

  test('入库日期：今天、昨天，今年的写月-日，更早的只写年份', () => {
    const now = new Date(2026, 11, 8, 9, 30);
    assert.equal(addedLabel(at(2026, 12, 8, 0), now), '今天');
    assert.equal(addedLabel(at(2026, 12, 7, 23), now), '昨天');
    assert.equal(addedLabel(at(2026, 12, 6, 23), now), '12-06');
    assert.equal(addedLabel(at(2026, 1, 1, 0), now), '01-01');
    assert.equal(addedLabel(at(2025, 12, 31, 23), now), '2025');
    assert.equal(addedLabel(at(2026, 1, 1, 0), new Date(2026, 0, 2, 8)), '昨天', '跨年的昨天也是昨天');
  });

  test('入库日期的完整写法', () => {
    assert.equal(addedTitle(at(2026, 3, 4)), '2026-03-04 入库');
  });
});
