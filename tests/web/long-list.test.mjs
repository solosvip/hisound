/* 长列表（工单-031）：几千个音效时页面里只画眼前几排，滚到哪都看得到行、滚到底看得到最后一首，滚动条和全画出来一样长；
   星标、选中、正在放的那首滚走再滚回来照样标着；滚到中间点星标，翻牌和全画出来时一样；搜索、点分类也只画眼前几排。
   用 1,500 个假音效（各是一小段没声音的 wav；编号逢百的长 8 秒，留着试放）。 */
import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { openPage, skipWithoutChrome, startServer } from './harness.mjs';
import { loaded } from './selectors.mjs';

const skip = skipWithoutChrome();
const COUNT = 1500, ROW = 48;
const SFX = Object.fromEntries(Array.from({ length: COUNT }, (_, i) => {
  const n = String(i + 1).padStart(4, '0');
  return [i < 1000 ? `转场/快速嗖/嗖 ${n}.wav` : `环境/水/水 ${n}.wav`, (i + 1) % 100 ? 0.1 + (i % 40) / 100 : 8];
}));
const LIST = `document.querySelector('#sfx')`;
const rows = `[...document.querySelectorAll('#sfx .list-item[data-id]')]`;
const indexes = `${rows}.map((r) => +r.querySelector('.list-item-index').textContent)`;
const STARS = `document.querySelector('.app-nav[data-for="sfx"] [data-view="star"] .nav-item-count').textContent`;
const button = (id, act) => `document.querySelector('#sfx .list-item[data-id="${id}"] [data-act="${act}"]')`;
/** 眼前从上到下有没有露白：看得见的那一段，每一个高度上都有行。 */
const noGaps = `(() => { const l = ${LIST}, rs = ${rows};
  for (let y = l.scrollTop + 8; y < l.scrollTop + l.clientHeight - 8; y += ${ROW / 2}) {
    if (!rs.some((r) => r.offsetTop <= y && r.offsetTop + r.offsetHeight > y)) return y;
  }
  return true; })()`;

describe('长列表只画眼前几排', { skip }, () => {
  let server, page;
  const scrollTo = async (top) => {
    await page.run(`${LIST}.scrollTop = ${top}`);
    await page.waitFor(`${noGaps} === true`, `滚到 ${top} 后眼前都有行`);
  };
  before(async () => {
    server = await startServer([{ title: '晨光', artist: '假歌手', dur: 6 }], { sfx: SFX });
    page = await openPage({ width: 1440, height: 900 });
    await page.goto(`${server.url}/`);
    await page.waitFor(loaded, '音乐列表画出来');
    await page.click('[data-mode="sfx"]');
    await page.waitFor(`document.querySelector('.page-title-count')?.textContent === '${COUNT} 个'`, '音效列表画出来', 30000);
  });
  after(async () => {
    await page?.close();
    await server?.stop();
  });

  test('只画眼前几排：页面里的行少，滚动条和 1,500 个全画出来一样长', async () => {
    const drawn = await page.run(`${rows}.length`);
    assert.ok(drawn > 0 && drawn < 120, `画了 ${drawn} 行`);
    assert.ok(await page.run(`${LIST}.scrollHeight`) >= Math.ceil(COUNT / 2) * ROW, '两栏时 750 排的高');
    assert.equal(await page.run(noGaps), true);
    assert.deepEqual((await page.run(indexes)).slice(0, 4), [1, 2, 3, 4], '从第一首开始，两栏一排两首');
  });

  test('滚到中间、滚到底：眼前都有行，序号接得上，最后一首是 1500', async () => {
    await scrollTo(300 * ROW);
    const mid = await page.run(indexes);
    assert.ok(mid.includes(601) && mid.includes(640), `滚到第 300 排看得到第 601 首往后（画了 ${mid[0]}～${mid.at(-1)}）`);
    assert.deepEqual(mid, Array.from({ length: mid.length }, (_, i) => mid[0] + i), '画出来的是连着的一段');
    assert.equal(mid[0] % 2, 1, '每一段从一排的左边开始，两栏不错位');
    await scrollTo(10 ** 7);
    assert.equal((await page.run(indexes)).at(-1), COUNT);
    assert.ok(await page.run(`${rows}.length`) < 120);
  });

  test('星标、选中的那首滚走再滚回来照样亮着', async () => {
    await scrollTo(0);
    const first = await page.run(`${rows}[2].dataset.id`);
    await page.run(`${rows}[2].querySelector('[data-act="star"]').click()`);
    await page.waitFor(`${rows}[0].dataset.id === ${JSON.stringify(first)}`, '星标的排到最前面');
    await page.run(`${rows}[1].click()`);
    const picked = await page.run(`${rows}[1].dataset.id`);
    await scrollTo(10 ** 7);
    await scrollTo(0);
    assert.equal(await page.run(`${rows}[0].querySelector('[data-act="star"]').classList.contains('is-on')`), true, '星标还亮着');
    assert.equal(await page.run(`document.querySelector('#sfx .list-item[data-id="${picked}"]').classList.contains('is-selected')`), true, '选中还在');
    await page.run(`${rows}[0].querySelector('[data-act="star"]').click()`);              // 取消星标，不影响后面
    await page.waitFor(`${STARS} === '0'`, '取消了');
  });

  test('滚到中间点星标：翻牌和全画出来时一样——它往前挪了，各首从上面一格滚进来，从它离开的那一格开始；眼前不跳', async () => {
    await page.reduceMotion(false);                                // 检查机的系统可能开着「减少动态效果」，那样不翻牌
    await scrollTo(300 * ROW);
    const [hero, prev] = await page.run(`(() => { const l = ${LIST}, rs = ${rows};
      const i = rs.findIndex((r) => r.offsetTop > l.scrollTop + 200);
      return [rs[i].dataset.id, rs[i - 1].dataset.id]; })()`);
    const top = await page.run(`${LIST}.scrollTop`);
    await page.run(`(() => {                                       // 记下翻牌让谁动了、从哪滚进来、排第几个动
      window.rolled = [];
      window.realAnimate = Element.prototype.animate;
      Element.prototype.animate = function (keyframes, options) {
        if (options?.id === 'reorder') rolled.push({ who: this.dataset.id || '旧的样子', from: keyframes[0].translate, delay: options.delay || 0 });
        return realAnimate.call(this, keyframes, options);
      };
    })()`);
    try {
      await page.run(`${button(hero, 'star')}.click()`);
      await page.waitFor('rolled.length > 0', '翻牌');
      const moved = (await page.run('rolled')).filter((r) => r.who !== '旧的样子').sort((a, b) => a.delay - b.delay);
      assert.ok(moved.length > 0 && moved.every((r) => r.from === `0 -${ROW}px`), '往前挪：各首从上面一格滚进来');
      assert.equal(moved[0].who, prev, '从它离开的那一格开始（那一格现在是它前面那首）');
      assert.equal(await page.run(`${LIST}.scrollTop`), top, '眼前不跳');
      await scrollTo(0);
      assert.equal(await page.run(`${rows}[0].dataset.id`), hero, '它排到最前面');
    } finally {                                                    // 没过也收拾干净，不连累后面的测试
      await page.run('Element.prototype.animate = realAnimate');
      await page.waitFor(`${STARS} === '1'`, '星标存好了');
      await scrollTo(0);
      await page.run(`${button(hero, 'star')}.click()`);
      await page.waitFor(`${STARS} === '0'`, '取消了');
    }
  });

  test('正在放的那首滚走再滚回来：照样标着在放，放到哪、时间也对', async () => {
    await page.type('.search-field input', '0700');                // 编号逢百的长 8 秒：加星标让它排到最前面，好找
    await page.waitFor(`${rows}.length === 1`, '搜到一个');
    const long = await page.run(`${rows}[0].dataset.id`);
    await page.run(`${button(long, 'star')}.click()`);
    await page.waitFor(`${STARS} === '1'`, '加了星标');
    await page.type('.search-field input', '');
    const row = `document.querySelector('#sfx .list-item[data-id="${long}"]')`;
    await page.waitFor(`document.querySelector('.page-title-count').textContent === '${COUNT} 个' && !!${row}`, '回到全部，它在最前面那几个里');
    await page.run(`${button(long, 'play')}.click()`);
    await page.waitFor(`${row}.classList.contains('is-playing') && /^[1-7]\\.\\d 秒$/.test(${row}.querySelector('.list-item-duration').textContent)`,
      '放起来，时间往前走');
    await scrollTo(10 ** 7);
    assert.equal(await page.run(`document.querySelectorAll('#sfx .is-playing').length`), 0, '没画它，也没别的标成在放');
    await scrollTo(0);
    assert.equal(await page.run(`${row}.classList.contains('is-playing')`), true, '画回来还标着在放');
    assert.match(await page.run(`${row}.querySelector('.list-item-duration').textContent`), /^[1-8]\.\d 秒$/, '时间是放到的，不是 8.0 秒');
    assert.notEqual(await page.run(`${row}.querySelector('.waveform').style.getPropertyValue('--p')`), '', '波形上有进度');
    await page.run(`${row}.querySelector('.cover').click()`);     // 正在放的那首点封面停下
    await page.waitFor(`!document.querySelector('#sfx .is-playing')`, '停了');
    await page.run(`${button(long, 'star')}.click()`);
    await page.waitFor(`${STARS} === '0'`, '取消了');
  });

  test('点分类、搜索也只画眼前几排；换分类从最上面看起，眼前不缺行', async () => {
    await scrollTo(300 * ROW);
    await page.click('.app-categories [data-category="环境"]:not([data-sub])');
    await page.waitFor(`document.querySelector('.page-title-count').textContent === '500 个'`, '环境 500 个');
    await page.waitFor(`${noGaps} === true`, '眼前都有行');
    assert.ok(await page.run(`${rows}.length`) < 120);
    assert.equal(await page.run(`${LIST}.scrollTop`), 0, '换分类从最上面看起');
    assert.equal((await page.run(indexes))[0], 1);
    await page.click('.app-nav[data-for="sfx"] [data-view="all"]');
    await page.type('.search-field input', '0777');
    await page.waitFor(`${rows}.length === 1`, '搜到一个');
    await page.type('.search-field input', '');
    await page.waitFor(`document.querySelector('.page-title-count').textContent === '${COUNT} 个'`, '清空搜索回到全部');
  });

  test('页面上没有没接住的脚本错误', () => {
    assert.deepEqual(page.errors, []);
  });
});
