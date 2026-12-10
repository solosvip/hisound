/* 新页面（首页，工单-005 建、工单-011 换到首页）的底子：列表、搜索、音乐｜音效切换、键盘、出错。用假曲库起服务，在无头 Chrome 里打开真页面，读出页面上显示的东西来断言。 */
import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { openPage, skipWithoutChrome, startServer } from './harness.mjs';
import { loaded, shown, titles } from './selectors.mjs';

const skip = skipWithoutChrome();
const SONGS = [
  { title: '夏日汽水', artist: '橘子海岸', added: '2026-12-01T10:00:00' },
  { title: 'Neon Drift', artist: 'Polar Youth', added: '2026-12-07T10:00:00' },
  { title: '雾中灯塔', artist: 'Neon Rivers', added: '2026-11-02T10:00:00' },
  ...Array.from({ length: 9 }, (_, i) => ({ title: `占位歌 ${i + 1}`, artist: '占位歌手', added: `2025-0${i + 1}-01T10:00:00` })),
];

describe('新页面：全部歌曲', { skip }, () => {
  let server, page;
  before(async () => {
    server = await startServer(SONGS);
    page = await openPage();
    await page.goto(`${server.url}/`);
    await page.waitFor(loaded, '列表画出来');
  });
  after(async () => {
    await page?.close();
    await server?.stop();
  });

  test('列出全部歌曲：首数、最近入库的在前、序号从 1 数起', async () => {
    assert.equal(await page.run(`document.querySelector('h1').textContent`), '全部歌曲');
    assert.equal(await page.run(`document.querySelector('.page-title-count').textContent`), '12 首');
    assert.equal(await page.run(`document.querySelector('.app-nav:not([hidden]) .nav-item-count').textContent`), '12');
    assert.deepEqual((await page.run(titles)).slice(0, 3), ['Neon Drift', '夏日汽水', '雾中灯塔']);
    assert.deepEqual(await page.run(`${shown}.map((r) => r.querySelector('.list-item-index').textContent)`),
      Array.from({ length: 12 }, (_, i) => String(i + 1)));
    assert.equal(await page.run(`document.querySelector('.list-item-artist').textContent`), 'Polar Youth');
  });

  test('左上角的「hiSound」用无衬线字体；设置只在 Mac App 里有，浏览器里左边栏底下没有齿轮', async () => {
    const family = await page.run(`getComputedStyle(document.querySelector('.brand b')).fontFamily`);
    assert.match(family, /sans-serif$/, '2026-12-09 维护者定：hiSound 字样用无衬线');
    assert.doesNotMatch(family, /Songti|STSong/);
    assert.equal(await page.run(`!!document.querySelector('.app-sidebar-foot .icon-button')`), false);
  });

  test('序号那一列按曲库总首数（12 首，两位）定宽', async () => {
    assert.equal(await page.run(`getComputedStyle(document.querySelector('#list')).getPropertyValue('--list-item-index-digits')`), '2');
  });

  test('搜索歌名或歌手，序号重新从 1 数；搜不到有说明；清空后全部回来', async () => {
    await page.type('.search-field input', 'neon');
    assert.deepEqual(await page.run(titles), ['Neon Drift', '雾中灯塔']);
    assert.equal(await page.run(`document.querySelector('.page-title-count').textContent`), '2 首');
    assert.equal(await page.run(`document.querySelector('#list .list-item:last-child .list-item-index').textContent`), '2');
    await page.type('.search-field input', '没有这首');
    assert.equal(await page.run(`document.querySelector('#list .empty-state-title').textContent`), '没有找到');
    await page.type('.search-field input', '');
    assert.equal((await page.run(titles)).length, 12);
  });

  test('切到音效：还没有音效库时说明该放在哪；切回来列表还在；重开页面记得上次看的是哪个', async () => {
    await page.click('[data-mode="sfx"]');
    await page.waitFor(`document.querySelector('#sfx:not([hidden]) .empty-state-title')?.textContent === '还没有音效库'`, '说明音效库不在');
    assert.match(await page.run(`document.querySelector('#sfx .empty-state-detail').textContent`), /\/音效」，把音效放进去（按大类、小类分好文件夹）/, '默认是曲库旁边的「音效」');
    assert.equal(await page.run(`document.querySelector('#list').hidden`), true);
    assert.equal(await page.run(`document.querySelector('h1').textContent`), '全部音效');
    assert.equal(await page.run(`document.querySelector('[data-mode="sfx"]').getAttribute('aria-selected')`), 'true');
    await page.reload();
    await page.waitFor(`document.querySelector('[data-mode="sfx"]')?.classList.contains('is-active')`, '重开后还在音效');
    await page.click('[data-mode="music"]');
    await page.waitFor(loaded, '切回音乐后列表在');
    assert.equal((await page.run(titles)).length, 12);
  });

  test('切到音效再切回来，列表还停在原来滚到的地方；顶栏底下的细线跟着显示的那一块走', async () => {
    const list = `document.querySelector('#list')`, lined = `document.querySelector('.app-topbar').classList.contains('is-lined')`;
    await page.run(`${list}.style.height = '120px'`);             // 12 首在 900 高的窗口里不用滚，把列表压矮才滚得动
    try {
      await page.run(`${list}.scrollTop = 60`);
      await page.waitFor(lined, '列表往下滚了，顶栏出细线');
      await page.click('[data-mode="sfx"]');
      assert.equal(await page.run(lined), false, '音效那一块没滚，不出细线');
      await page.click('[data-mode="music"]');
      assert.equal(await page.run(`${list}.scrollTop`), 60, '切回来还停在原处');
      assert.equal(await page.run(lined), true, '切回来细线也回来');
    } finally {
      await page.run(`${list}.scrollTop = 0; ${list}.style.height = ''`);
    }
  });

  test('键盘：⌘F 或 / 跳到搜索框、Esc 清空搜索；在两格切换上按左右方向键换音乐、音效', async () => {
    const inSearch = `document.activeElement === document.querySelector('.search-field input')`;
    await page.run('document.activeElement.blur()');
    await page.shortcut('f', { metaKey: true });
    assert.equal(await page.run(inSearch), true, '⌘F 跳到搜索框');
    await page.run('document.activeElement.blur()');
    await page.key('/');
    assert.equal(await page.run(inSearch), true, '/ 跳到搜索框');
    assert.equal(await page.run(`document.querySelector('.search-field input').value`), '', '按 / 不会把 / 打进搜索框');
    await page.type('.search-field input', 'neon');
    await page.run('document.activeElement.blur()');
    await page.key('Escape');
    assert.equal(await page.run(`document.querySelector('.search-field input').value`), '', '不在搜索框里按 Esc 也清空');
    assert.equal((await page.run(titles)).length, 12);
    await page.run(`document.querySelector('[data-mode="music"]').focus()`);
    await page.key('ArrowRight');
    assert.equal(await page.run(`document.querySelector('#sfx').hidden`), false, '右方向键切到音效');
    await page.key('ArrowLeft');
    assert.equal(await page.run(`document.querySelector('#list').hidden`), false, '左方向键切回音乐');
  });

  test('页面上没有没接住的脚本错误', () => {
    assert.deepEqual(page.errors, []);
  });
});

describe('新页面：开着的时候服务关了', { skip }, () => {
  let server, page;
  before(async () => {
    server = await startServer(SONGS.slice(0, 4));
    page = await openPage({ width: 1600 });                        // 宽到每首都放得下波形，打开就会去拿波形
  });
  after(async () => {
    await page?.close();
    await server?.stop();
  });

  test('列表留着，上面说一句连不上；服务回来后点「重试」就好了', async () => {
    await page.failRequests('/api/peaks');
    await page.goto(`${server.url}/`);
    await page.waitFor(`document.querySelector('#list > .error-message')`, '列表上面的出错说明');
    assert.match(await page.run(`document.querySelector('#list > .error-message').textContent`), /连不上 hiSound 的服务/);
    assert.equal((await page.run(titles)).length, 4, '列表还在');
    await page.failRequests('/api/peaks', false);
    await page.click('#list .error-message button');
    await page.waitFor(`!document.querySelector('#list > .error-message') && ${loaded}`, '重试后说明消失、列表还在');
  });

  test('页面上没有没接住的脚本错误', () => {
    assert.deepEqual(page.errors, []);
  });
});

describe('新页面：空曲库、服务没开', { skip }, () => {
  let server, page;
  before(async () => {
    server = await startServer([]);
    page = await openPage();
  });
  after(async () => {
    await page?.close();
    await server?.stop();
  });

  test('曲库是空的：说明怎么放歌', async () => {
    await page.goto(`${server.url}/`);
    await page.waitFor(`document.querySelector('#list .empty-state-title')`, '空列表的说明');
    assert.equal(await page.run(`document.querySelector('#list .empty-state-title').textContent`), '曲库里还没有歌');
    assert.equal(await page.run(`document.querySelector('.page-title-count').textContent`), '0 首');
  });

  test('读不到曲库：显示连不上的说明；服务回来后点「重试」就好了', async () => {
    await page.failRequests('/api/songs');
    await page.goto(`${server.url}/`);
    await page.waitFor(`document.querySelector('#list .error-message')`, '出错的说明');
    assert.match(await page.run(`document.querySelector('#list .error-message').textContent`), /连不上 hiSound 的服务/);
    await page.failRequests('/api/songs', false);
    await page.click('#list .error-message button');
    await page.waitFor(`document.querySelector('#list .empty-state-title')?.textContent === '曲库里还没有歌'`, '重试后读到曲库');
  });

  test('页面上没有没接住的脚本错误', () => {
    assert.deepEqual(page.errors, []);
  });
});
