/* 问答台网页（scripts/ask，工单-002）：点选项的缩略图是放大看，不会改掉已经选好、交出去的答案；
   交给 AI 以后又改了的题，标出「改过，还没交」。用临时文件夹起问答台，在无头 Chrome 里像人一样用鼠标点，再读它存下的答案文件。 */
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { after, before, describe, test } from 'node:test';
import { openPage, skipWithoutChrome, startAsk } from './harness.mjs';

const skip = skipWithoutChrome();
const NAME = '缩略图';
const PAGE = {
  title: '测缩略图', revision: 1, intro: '只给测试用',
  items: [{
    id: 'pick', kind: 'question', revision: 1, title: '选一个', scene: '场景',
    options: [{ key: 'A', label: '甲方案', preview: 'a.html' }, { key: 'B', label: '乙方案', preview: 'b.html' }],
    recommend: 'A', why: '因为', default: '按 A',
  }],
};
const opt = (key) => `[data-id="pick"] .opt:has(input[value="${key}"])`;
const CHIP = `document.querySelector('[data-chip="pick"]').textContent`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

describe('问答台：缩略图和交过以后改答案', { skip }, () => {
  let ask, page;
  /** 问答台存下的答案（answers.json）；还没存过时是空的。 */
  const saved = () => {
    const f = join(ask.home, NAME, 'answers.json');
    return existsSync(f) ? JSON.parse(readFileSync(f, 'utf-8')) : { items: {} };
  };
  /** 等到 check(存下的答案) 为真；最多 5 秒。 */
  async function untilSaved(check, what) {
    for (let i = 0; i < 50; i++) {
      if (check(saved())) return;
      await sleep(100);
    }
    assert.fail(`等了 5 秒，答案文件里还没有：${what}（现在是 ${JSON.stringify(saved())}）`);
  }
  const clickCenter = async (selector) => {
    const { x, y } = await page.center(selector);
    await page.clickAt(x, y);
  };

  before(async () => {
    ask = await startAsk({ [NAME]: { 'page.json': PAGE, 'a.html': '<p>甲</p>', 'b.html': '<p>乙</p>' } });
    page = await openPage({ width: 1280, height: 900 });
    await page.goto(`${ask.url}/p/${encodeURIComponent(NAME)}/`);
    await page.waitFor(`document.querySelectorAll('[data-id="pick"] .opt').length === 2`, '两个选项画出来');
  });
  after(async () => {
    await page?.close();
    await ask?.stop();
  });

  test('选 B 交给 AI 以后，点 A 的缩略图只是放大看，答案还是 B', async () => {
    await clickCenter(`${opt('B')} .opt-label`);
    await untilSaved((a) => a.items.pick?.choice?.[0] === 'B', '选了 B');
    await page.click('#submit');
    await untilSaved((a) => !!a.submitted, '交给 AI 了');
    await page.waitFor(`${CHIP} === '已答'`, '这题标着已答');

    assert.match(await page.run(`document.querySelector('${opt('A')} .thumb').getAttribute('href')`), /a\.html$/, '缩略图是指向 A 原型的链接');
    await clickCenter(`${opt('A')} .thumb`);
    for (let i = 0; i < 50 && !(await page.tabs()).some((u) => u.endsWith('/a.html')); i++) await sleep(100);
    assert.ok((await page.tabs()).some((u) => u.endsWith('/a.html')), '点缩略图在新窗口打开了 A 的原型');
    await page.front();                                             // 像人看完大图切回问答页；不切回来，后台的页收不到鼠标
    await sleep(900);                                               // 比网页存答案的等待（450 毫秒）长，真要改了这时已经存了
    assert.equal(await page.run(`document.querySelector('${opt('A')} input').checked`), false, 'A 没被选上');
    assert.equal(await page.run(`document.querySelector('${opt('B')} input').checked`), true, 'B 还选着');
    assert.deepEqual(saved().items.pick.choice, ['B'], '存下的答案还是 B');
    assert.equal(await page.run(CHIP), '已答');
  });

  test('交过以后改选 A：这题标「改过，还没交」，再交一次才变回已答', async () => {
    await sleep(1100);                                              // 存答案的时间只精确到秒：隔开一秒，「改过」看得出来
    await clickCenter(`${opt('A')} .opt-label`);
    await page.waitFor(`${CHIP} === '改过，还没交'`, '马上标出改过');
    await untilSaved((a) => a.items.pick?.choice?.[0] === 'A', '改成了 A');
    await sleep(200);
    assert.equal(await page.run(CHIP), '改过，还没交', '存好以后仍然标着');
    assert.equal(await page.run(`document.querySelector('#submit').textContent`), '再次交给 AI');
    await page.click('#submit');
    await page.waitFor(`${CHIP} === '已答'`, '再交一次变回已答');
  });

  test('页面上没有没接住的脚本错误', () => {
    assert.deepEqual(page.errors, []);
  });
});
