/* 长列表只画眼前几排（web/app/list-window.js，工单-031）：该画哪一段、什么时候不用重画。不碰页面，直接调。 */
import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import { BUFFER_ROWS, covers, KEEP_ROWS, sliceFor } from '../../web/app/list-window.js';

const ROW = 48;
const view = (top, extra = {}) => ({ count: 5309, cols: 2, rowH: ROW, top, viewH: 900, ...extra });

describe('只画眼前几排', () => {
  test('在最上面：从第一首画到眼前再往下多几排，下面没画的用空白撑着，总高和全画出来一样', () => {
    const s = sliceFor(view(0));
    const rows = Math.ceil(900 / ROW) + BUFFER_ROWS;
    assert.deepEqual([s.start, s.end, s.before], [0, rows * 2, 0]);
    assert.equal(s.before + (s.end - s.start) / 2 * ROW + s.after, Math.ceil(5309 / 2) * ROW);
  });

  test('滚到中间：眼前上下各多画几排，从一排的第一首开始画（两栏不错位）', () => {
    const s = sliceFor(view(1000 * ROW + 10));
    assert.equal(s.start, (1000 - BUFFER_ROWS) * 2);
    assert.equal(s.start % 2, 0);
    assert.equal(s.before, (1000 - BUFFER_ROWS) * ROW);
    assert.ok(s.end >= (1000 + Math.ceil(900 / ROW)) * 2, '眼前看得见的都画了');
  });

  test('滚到底：画到最后一首，下面没有空白；单数首时最后一排只有一首', () => {
    const s = sliceFor(view(10 ** 7));
    assert.deepEqual([s.end, s.after], [5309, 0]);
  });

  test('列表刚变短、滚到的地方还没跟上：按滚到底算，不会画出空的一段', () => {
    const s = sliceFor(view(2000 * ROW, { count: 30 }));
    assert.deepEqual([s.start, s.end, s.before, s.after], [0, 30, 0, 0]);
  });

  test('首数少：一次全画', () => {
    assert.deepEqual([sliceFor(view(0, { count: 12 })).start, sliceFor(view(0, { count: 12 })).end], [0, 12]);
  });

  test('滚一点点不重画；滚得多、栏数变了、首数变了才重画', () => {
    const s = sliceFor(view(500 * ROW));
    assert.equal(covers(s, view(500 * ROW + (BUFFER_ROWS - KEEP_ROWS) * ROW)), true, '还在多画的那几排里');
    assert.equal(covers(s, view(500 * ROW + (BUFFER_ROWS - KEEP_ROWS + 1) * ROW)), false, '快露出没画的地方了');
    assert.equal(covers(s, view(500 * ROW, { cols: 3 })), false, '窗口变宽，一排多了一首');
    assert.equal(covers(s, view(500 * ROW, { count: 5308 })), false);
    assert.equal(covers(null, view(0)), false, '还没画过');
  });
});
