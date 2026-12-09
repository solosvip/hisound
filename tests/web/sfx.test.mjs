/* 音效页（规格-04、工单-021）：切到音效看到音效库里的音效，按分类看、搜索、排序、悬停试听、星标、右键菜单、永久删除。
   假音效库里每个音效是一段没声音的 wav，无头 Chrome 真的会放起来（静音），所以能看到放的时间往前走。 */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { after, before, describe, test } from 'node:test';
import { openPage, skipWithoutChrome, startServer } from './harness.mjs';
import { hover, loaded, rightClick, text } from './selectors.mjs';

const skip = skipWithoutChrome();
const SFX = { '转场/嗖.wav': 0.8, '转场/上升.wav': 3, '环境/城市/雨声.wav': 6, '叮.wav': 1.2 };
const id = (rel) => `fx-${createHash('sha1').update(rel).digest('hex').slice(0, 16)}`;
const row = (rel) => `#sfx .list-item[data-id="${id(rel)}"]`;
const names = `[...document.querySelectorAll('#sfx .list-item:not(.is-skeleton, .is-ghost)')].map((r) => r.querySelector('.list-item-title').textContent)`;
const playing = `(document.querySelector('#sfx .list-item.is-playing')?.dataset.id ?? null)`;
const SIDEBAR = { x: 100, y: 700 };                                // 左边栏里一块空地：鼠标挪到这里就离开了列表
const sorted = (a) => [...a].sort();

describe('音效页', { skip }, () => {
  let server, page;
  before(async () => {
    server = await startServer([{ title: '晨光', artist: '假歌手', dur: 6 }], { sfx: SFX });
    page = await openPage({ width: 1600 });                        // 宽到每个都放得下波形
    await page.goto(`${server.url}/`);
    await page.waitFor(loaded, '音乐列表画出来');
    await page.click('[data-mode="sfx"]');
    await page.waitFor(`${names}.length === 4`, '音效列表画出来');
  });
  after(async () => {
    await page?.close();
    await server?.stop();
  });

  test('列出音效库里的音效：第二行是分类，时长到 0.1 秒；左边栏按分类列出个数；顶栏没有添加音乐', async () => {
    assert.deepEqual(sorted(await page.run(names)), sorted(['嗖', '上升', '雨声', '叮']));
    assert.equal(await page.run(text(`${row('环境/城市/雨声.wav')} .list-item-artist`)), '环境', '更深的文件夹算第一层那一类');
    assert.equal(await page.run(text(`${row('叮.wav')} .list-item-artist`)), '未分类');
    assert.equal(await page.run(text(`${row('转场/嗖.wav')} .list-item-duration`)), '0.8 秒');
    assert.deepEqual(await page.run(`[...document.querySelectorAll('${row('叮.wav')} [data-act]')].map((b) => b.dataset.act)`),
      ['play', 'star', 'finder', 'delete'], '没有比较区');
    assert.deepEqual(await page.run(`[...document.querySelectorAll('.app-categories .nav-item')].map((a) => a.textContent.trim())`),
      ['环境1', '转场2', '未分类1'], '分类按名字排，「未分类」最后');
    assert.equal(await page.run(text('h1')), '全部音效');
    assert.equal(await page.run(text('.page-title-count')), '4 个');
    assert.equal(await page.run(text('.app-sidebar-foot')), '4 个音效');
    assert.equal(await page.run(`document.querySelector('[data-act="add"]').closest('[hidden]') !== null`), true, '添加音乐只在音乐那边');
  });

  test('点分类只看这一类；搜索名字和分类；两边搜的字各记各的', async () => {
    await page.click('.app-categories [data-category="转场"]');
    assert.deepEqual(sorted(await page.run(names)), sorted(['嗖', '上升']));
    assert.equal(await page.run(text('h1')), '转场');
    await page.click('.app-nav[data-for="sfx"] [data-view="all"]');
    await page.type('.search-field input', '环境');
    assert.deepEqual(await page.run(names), ['雨声'], '搜分类名也找得到');
    await page.type('.search-field input', '没有这个');
    assert.equal(await page.run(text('#sfx .empty-state-title')), '没有找到');
    await page.click('[data-mode="music"]');
    assert.equal(await page.run(`document.querySelector('.search-field input').value`), '', '音乐那边没搜东西');
    assert.equal(await page.run(`document.querySelectorAll('#list .list-item[data-id]').length`), 1);
    await page.click('[data-mode="sfx"]');
    await page.waitFor(`document.querySelector('.search-field input').value === '没有这个'`, '切回来还是刚才搜的');
    await page.run('document.activeElement.blur()');
    await page.key('Escape');
    await page.waitFor(`${names}.length === 4`, 'Esc 清空搜索，全部回来');
  });

  test('排序菜单换成音效的说法；按时长排长的在前', async () => {
    await page.click('[data-act="sort"]');
    assert.deepEqual(await page.run(`[...document.querySelectorAll('.menu-item[data-sort]')].map((b) => b.textContent.trim())`),
      ['最近放进来', '名字', '分类', '时长']);
    await page.click('.menu-item[data-sort="dur"]');
    assert.deepEqual(await page.run(names), ['雨声', '上升', '叮', '嗖']);
    assert.equal(await page.run(text('.sort-label')), '时长');
    await page.click('[data-act="sort"]');
    await page.click('.menu-item[data-sort="date"]');
  });

  test('悬停试听：停在哪个就放哪个，时间写到 0.1 秒；移出列表就停；切到音乐也停', async () => {
    await hover(page, `${row('环境/城市/雨声.wav')} .list-item-text`);
    await page.waitFor(`${playing} === ${JSON.stringify(id('环境/城市/雨声.wav'))}`, '放雨声');
    await page.waitFor(`/^[1-5]\\.\\d 秒$/.test(${text(`${row('环境/城市/雨声.wav')} .list-item-duration`)})`, '时长那里换成放到的时间');
    await page.mouse('mouseMoved', SIDEBAR.x, SIDEBAR.y);
    await page.waitFor(`${playing} === null`, '鼠标离开列表就停');
    assert.equal(await page.run(text(`${row('环境/城市/雨声.wav')} .list-item-duration`)), '6.0 秒', '停了时长恢复');
    await hover(page, `${row('转场/上升.wav')} .list-item-text`);
    await page.waitFor(`${playing} === ${JSON.stringify(id('转场/上升.wav'))}`, '放上升');
    await page.click('[data-mode="music"]');
    await page.waitFor(`${playing} === null`, '切到音乐就停');
    await page.click('[data-mode="sfx"]');
  });

  test('星标：点星星收进星标，和歌的星标存在一起；右键菜单是星标、在访达中显示、永久删除', async () => {
    await page.waitFor(`${names}.length === 4`, '列表在');
    await page.click(`${row('叮.wav')} [data-act="star"]`);
    await page.waitFor(`document.querySelector('${row('叮.wav')} [data-act="star"]').classList.contains('is-on')`, '星星亮了');
    assert.equal(await page.run(text('.app-nav[data-for="sfx"] [data-view="star"] .nav-item-count')), '1');
    assert.equal(await page.run(text('.app-nav[data-for="music"] [data-view="star"] .nav-item-count')), '0', '歌的星标数不算音效');
    assert.ok(id('叮.wav') in (await (await fetch(`${server.url}/api/songs`)).json()).stars, '存下来了，刷新也在');
    await page.click('.app-nav[data-for="sfx"] [data-view="star"]');
    assert.deepEqual(await page.run(names), ['叮']);
    await rightClick(page, `${row('叮.wav')} .list-item-text`);
    assert.deepEqual(await page.run(`[...document.querySelectorAll('.menu.is-context .menu-item')].map((b) => b.textContent.trim())`),
      ['取消星标', '在访达中显示', '永久删除…']);
    await page.key('Escape');
    await page.click('.app-nav[data-for="sfx"] [data-view="all"]');
  });

  test('开页面就在音效页：星标照样亮着、排在最前面（音效比曲库先读到时也是）', async () => {
    await page.reload();
    await page.waitFor(`${names}.length === 4`, '重开后直接是音效列表');
    await page.waitFor(`document.querySelector('${row('叮.wav')} [data-act="star"]')?.classList.contains('is-on')`, '星星亮着');
    assert.equal((await page.run(names))[0], '叮', '星标的排在最前面');
  });

  test('永久删除：先问一句，确认后那个音效从列表和音效库里都没了；右键菜单最后一项是永久删除', async () => {
    await rightClick(page, `${row('转场/嗖.wav')} .list-item-text`);
    const items = await page.run(`[...document.querySelectorAll('.menu.is-context .menu-item')].map((b) => b.textContent.trim())`);
    assert.equal(items.at(-1), '永久删除…');
    await page.key('Escape');
    await page.click(`${row('转场/嗖.wav')} [data-act="delete"]`);
    await page.waitFor(`document.querySelector('.dialog-title')?.textContent === '永久删除「嗖」？'`, '先问一句');
    await page.click('[data-answer="yes"]');
    await page.waitFor(`${names}.length === 3`, '列表里没了');
    assert.ok(!(await page.run(names)).includes('嗖'));
    await page.waitFor(`document.querySelector('.toast')?.textContent.includes('已永久删除「嗖」')`, '提示删掉了');
    const left = (await (await fetch(`${server.url}/api/sfx`)).json()).effects.map((e) => e.name);
    assert.deepEqual(sorted(left), sorted(['上升', '雨声', '叮']), '音效库里也没了');
  });

  test('页面上没有没接住的脚本错误', () => {
    assert.deepEqual(page.errors, []);
  });
});
