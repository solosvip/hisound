/* 新页面上听和挑（规格-01）：悬停试听、点波形跳着听、悬停试听开关、比较区、永久删除。
   假曲库里每首是一段 6 秒没声音的音频，无头 Chrome 真的会放起来（静音），所以能看到放的时间往前走。 */
import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { openPage, skipWithoutChrome, startServer } from './harness.mjs';
import { daysAgo, hover, loaded, playing, rowOf, songId, text, titles, TRACE_PLAYBACK, trail } from './selectors.mjs';

const skip = skipWithoutChrome();
const SONGS = ['晨光', '夜色', '海浪', '山风', '细雨', '落日', '星河', '雪原'].map((title, i) => ({ title, artist: '假歌手', dur: 6, added: daysAgo(i + 1) }));
const id = (title) => songId(SONGS, title);
const row = (title) => rowOf(id(title));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const cards = `[...document.querySelectorAll('.compare-card .compare-card-title span')].map((s) => s.textContent)`;
const toastSays = (part) => `document.querySelector('.toast')?.textContent.includes(${JSON.stringify(part)})`;
const SIDEBAR = { x: 100, y: 500 };                                // 左边栏里一块空地：鼠标挪到这里就离开了列表

describe('新页面：听和挑', { skip }, () => {
  let server, page;
  const library = async () => (await fetch(`${server.url}/api/songs`)).json();
  const button = (title, act) => `document.querySelector('${row(title)} [data-act="${act}"]')`;
  const leaveList = async () => {
    await page.mouse('mouseMoved', SIDEBAR.x, SIDEBAR.y);
    await page.waitFor(`${playing} === null`, '鼠标离开列表就停');
  };
  before(async () => {
    server = await startServer(SONGS);
    page = await openPage({ width: 1600 });                        // 宽到每首都放得下波形
    await page.goto(`${server.url}/new`);
    await page.waitFor(loaded, '列表画出来');
    await page.run(TRACE_PLAYBACK);
  });
  after(async () => {
    await page?.close();
    await server?.stop();
  });

  test('悬停试听：鼠标停在哪首就从头放哪首，放的时间往前走；移出列表就停', async () => {
    await hover(page, `${row('晨光')} .list-item-text`);
    await page.waitFor(`${playing} === ${JSON.stringify(id('晨光'))}`, '放第一首');
    await page.waitFor(`${text(`${row('晨光')} .list-item-duration`)} === '0:01'`, '时长那里换成放到的时间');
    await hover(page, `${row('夜色')} .list-item-text`);
    await page.waitFor(`${playing} === ${JSON.stringify(id('夜色'))}`, '换到第二首');
    assert.equal(await page.run(`document.querySelectorAll('#list .list-item.is-playing').length`), 1, '上一首不再标着在放');
    assert.equal(await page.run(text(`${row('晨光')} .list-item-duration`)), '0:06', `上一首的时长恢复。经过：\n${await page.run(trail)}`);
    await leaveList();
  });

  test('点波形：从点的那个位置放', async () => {
    // 点在 6 成的地方（3.6 秒）：正中间换成整像素后可能落在 2.99 秒，显示成 0:02
    const box = await page.run(`(() => { const b = document.querySelector('${row('海浪')} .waveform').getBoundingClientRect();
      return { x: Math.round(b.x + b.width * 0.6), y: Math.round(b.y + b.height / 2) }; })()`);
    await page.clickAt(box.x, box.y);
    await page.waitFor(`${playing} === ${JSON.stringify(id('海浪'))}`, '放点的这首');
    assert.match(await page.run(text(`${row('海浪')} .list-item-duration`)), /^0:0[34]$/, '从 6 成的地方放');
    await leaveList();
  });

  test('关掉悬停试听：停在歌上不放，点封面上的播放键才放、再点停；重开页面还是关着，音量也还是调过的', async () => {
    const hoverButton = `document.querySelector('[data-act="hover"]')`, volume = `document.querySelector('.slider input')`;
    await page.run(`${volume}.value = 35; ${volume}.dispatchEvent(new Event('input', { bubbles: true }))`);
    await page.click('[data-act="hover"]');
    assert.equal(await page.run(`${hoverButton}.getAttribute('aria-pressed')`), 'false');
    assert.equal(await page.run(`document.body.classList.contains('no-hover-play')`), true);
    await hover(page, `${row('山风')} .list-item-text`);
    await sleep(400);
    assert.notEqual(await page.run(playing), id('山风'), '停在歌上不放');
    await page.run(`${button('山风', 'play')}.click()`);
    await page.waitFor(`${playing} === ${JSON.stringify(id('山风'))}`, '点播放键放');
    await page.click(`${row('山风')} .cover`);
    await page.waitFor(`${playing} === null`, '再点封面停');
    await page.reload();
    await page.waitFor(loaded, '重开后列表画出来');
    assert.equal(await page.run(`${hoverButton}.getAttribute('aria-pressed')`), 'false', '记得关着');
    assert.equal(await page.run(`${volume}.value`), '35', '记得音量');
    await page.click('[data-act="hover"]');
    assert.equal(await page.run(`${hoverButton}.getAttribute('aria-pressed')`), 'true');
    await page.mouse('mouseMoved', SIDEBAR.x, SIDEBAR.y);
  });

  test('比较区：放进三首；按 2 切到第二首、空格暂停、按 1 切回；再点亮着的比较键就移出；重开页面还在', async () => {
    for (const title of ['晨光', '夜色', '海浪']) await page.run(`${button(title, 'cmp')}.click()`);
    assert.deepEqual(await page.run(cards), ['晨光', '夜色', '海浪']);
    assert.equal(await page.run(text('.compare-dock-count')), '3 / 6');
    assert.equal(await page.run(`${button('晨光', 'cmp')}.classList.contains('is-on')`), true);
    assert.equal(await page.run(`${button('晨光', 'cmp')}.title`), '移出比较区');
    await page.run('document.activeElement.blur()');
    await page.key('2');
    assert.equal(await page.run(`document.querySelector('.compare-card.is-active').dataset.i`), '1', '第二张卡亮了');
    await page.waitFor(`${text('.compare-dock-time')} === '同一位置 0:01'`, '比较区在放，位置往前走');
    assert.equal(await page.run(playing), null, '比较区放的时候列表里没有哪一行在放');
    await page.key(' ');
    const paused = await page.run(text('.compare-dock-time'));
    await sleep(1200);
    assert.equal(await page.run(text('.compare-dock-time')), paused, '空格暂停，位置不再走');
    await page.key('1');
    assert.equal(await page.run(`document.querySelector('.compare-card.is-active').dataset.i`), '0', '切回第一张卡');
    await page.key(' ');
    await page.run(`${button('海浪', 'cmp')}.click()`);
    assert.deepEqual(await page.run(cards), ['晨光', '夜色'], '移出了');
    assert.equal(await page.run(`${button('海浪', 'cmp')}.title`), '加入比较区');
    await page.reload();
    await page.waitFor(loaded, '重开后列表画出来');
    assert.deepEqual(await page.run(cards), ['晨光', '夜色'], '重开页面还在');
  });

  test('比较区最多 6 首：满了说一句；清空', async () => {
    for (const title of ['海浪', '山风', '细雨', '落日']) await page.run(`${button(title, 'cmp')}.click()`);
    assert.equal(await page.run(`document.querySelectorAll('.compare-card').length`), 6);
    assert.equal(await page.run(`!!document.querySelector('.compare-dock .drop-slot')`), false, '满了不再留空位');
    await page.run(`${button('星河', 'cmp')}.click()`);
    await page.waitFor(toastSays('比较区已经放满 6 首了'), '说满了');
    assert.equal(await page.run(`document.querySelectorAll('.compare-card').length`), 6);
    await page.click('.compare-dock [data-act="clear"]');
    assert.equal(await page.run(`document.querySelectorAll('.compare-card').length`), 0);
    assert.equal(await page.run(`!!document.querySelector('.compare-dock .drop-slot')`), true);
  });

  test('删除一首：先问一句，回车、Esc 都不会删；确认后从列表和曲库里都没了', async () => {
    await page.run(`${button('雪原', 'delete')}.click()`);
    await page.waitFor(`document.querySelector('.dialog')`, '确认框');
    assert.equal(await page.run(text('.dialog-title')), '永久删除「雪原」？');
    assert.equal(await page.run(`document.activeElement === document.querySelector('.dialog')`), true, '焦点不在任何按钮上');
    await page.key('Enter');
    assert.equal(await page.run(`!!document.querySelector('.dialog')`), true, '按回车不会删');
    await page.key('Escape');
    assert.equal(await page.run(`!!document.querySelector('.dialog')`), false, 'Esc 关掉确认框');
    assert.equal((await page.run(titles)).length, 8, '没删');
    await page.run(`${button('雪原', 'delete')}.click()`);
    await page.waitFor(`document.querySelector('.dialog')`, '确认框');
    await page.click('.dialog [data-answer="yes"]');
    await page.waitFor(`${titles}.length === 7`, '列表里没了');
    await page.waitFor(toastSays('已永久删除「雪原」'), '说删掉了');
    assert.equal(await page.run(text('.page-title-count')), '7 首');
    assert.ok(!(await library()).songs.some((s) => s.id === id('雪原')), '曲库里也没了');
  });

  test('选中几首按 ⌫ 一起删；在比较区里的也跟着拿掉', async () => {
    await page.run(`${button('星河', 'cmp')}.click()`);
    assert.deepEqual(await page.run(cards), ['星河']);
    const first = await page.center(`${row('落日')} .list-item-text`), second = await page.center(`${row('星河')} .list-item-text`);
    await page.clickAt(first.x, first.y);
    await page.clickAt(second.x, second.y, 'left', 8);             // 按着 Shift 点：连着选到这一首
    assert.equal(await page.run(`document.querySelectorAll('#list .list-item.is-selected').length`), 2);
    await page.mouse('mouseMoved', SIDEBAR.x, SIDEBAR.y);
    await page.run('document.activeElement.blur()');
    await page.key('Backspace');
    await page.waitFor(`document.querySelector('.dialog')`, '确认框');
    assert.equal(await page.run(text('.dialog-title')), '永久删除这 2 首？');
    await page.click('.dialog [data-answer="yes"]');
    await page.waitFor(`${titles}.length === 5`, '两首都没了');
    assert.deepEqual(await page.run(cards), [], '比较区里的也拿掉了');
    assert.equal((await library()).songs.length, 5);
  });

  test('页面上没有没接住的脚本错误', () => {
    assert.deepEqual(page.errors, []);
  });
});
