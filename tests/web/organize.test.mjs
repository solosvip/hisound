/* 新页面上整理歌（规格-01）：最近添加、排序、星标、情绪（新建、放进、拖进、改名、拿出、删除）。
   用假曲库起服务，在无头 Chrome 里打开真页面操作，读页面上显示的东西，也问服务存下了什么。 */
import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { openPage, skipWithoutChrome, startServer } from './harness.mjs';
import { daysAgo, dragData, dragTo, loaded, menuChecked, menuPick, rightClick, rowOf, songId, text, titles } from './selectors.mjs';

const skip = skipWithoutChrome();
const SONGS = [
  { title: '晚风', artist: '林间小屋', dur: 200, added: daysAgo(2) },
  { title: 'Neon Drift', artist: 'Polar Youth', dur: 120, added: daysAgo(10) },
  { title: '雾中灯塔', artist: '', dur: 300, added: daysAgo(40) },
  { title: 'Alpha', artist: 'Zed', dur: 60, added: daysAgo(400) },
];
const id = (title) => songId(SONGS, title);
const MOOD = '.app-moods [data-mood]';
const toastSays = (part) => `document.querySelector('.toast')?.textContent.includes(${JSON.stringify(part)})`;

describe('新页面：整理歌', { skip }, () => {
  let server, page;
  const library = async () => (await fetch(`${server.url}/api/songs`)).json();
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

  test('最近添加：只列 30 天内入库的', async () => {
    assert.equal(await page.run(text('[data-view="recent"] .nav-item-count')), '2');
    await page.click('[data-view="recent"]');
    assert.equal(await page.run(text('h1')), '最近添加');
    assert.deepEqual(await page.run(titles), ['晚风', 'Neon Drift']);
    await page.click('[data-view="all"]');
    assert.equal((await page.run(titles)).length, 4);
  });

  test('排序：按时长是长的在前；按歌手时没写歌手的排最后；重开页面记得怎么排', async () => {
    await page.click('[data-act="sort"]');
    assert.equal(await page.run(`document.querySelector('.menu-anchor .menu').classList.contains('is-open')`), true, '排序菜单打开');
    await page.click('[data-sort="dur"]');
    assert.equal(await page.run(`document.querySelector('.menu-anchor .menu').classList.contains('is-open')`), false, '选完菜单收起');
    assert.deepEqual(await page.run(titles), ['雾中灯塔', '晚风', 'Neon Drift', 'Alpha']);
    assert.equal(await page.run(text('.sort-label')), '时长');
    await page.click('[data-act="sort"]');
    await page.click('[data-sort="artist"]');
    assert.equal((await page.run(titles)).at(-1), '雾中灯塔', '没写歌手的排最后');
    await page.reload();
    await page.waitFor(loaded, '重开后列表画出来');
    assert.equal(await page.run(text('.sort-label')), '歌手');
    await page.click('[data-act="sort"]');
    await page.click('[data-sort="date"]');
    assert.deepEqual(await page.run(titles), ['晚风', 'Neon Drift', '雾中灯塔', 'Alpha'], '最近入库的在前');
  });

  test('星标：点星星收进星标；在星标里再点一下，这首就不在了', async () => {
    const starButton = `document.querySelector('${rowOf(id('晚风'))} [data-act="star"]')`;
    await page.run(`${starButton}.click()`);
    await page.waitFor(`${starButton}.classList.contains('is-on')`, '星星亮了');
    assert.equal(await page.run(`${starButton}.title`), '取消星标');
    assert.equal(await page.run(text('[data-view="star"] .nav-item-count')), '1');
    assert.deepEqual(Object.keys((await library()).stars), [id('晚风')], '服务记下了');
    await page.click('[data-view="star"]');
    assert.deepEqual(await page.run(titles), ['晚风']);
    await page.run(`${starButton}.click()`);
    await page.waitFor(`${text('#list .empty-state-title')} === '还没有星标的歌'`, '星标里空了');
    assert.deepEqual((await library()).stars, {});
    await page.click('[data-view="all"]');
  });

  test('加了星标的排到最前面，换排序也在最前；取消星标回到原来的位置', async () => {
    const starButton = `document.querySelector('${rowOf(id('Alpha'))} [data-act="star"]')`;
    assert.deepEqual(await page.run(titles), ['晚风', 'Neon Drift', '雾中灯塔', 'Alpha']);
    await page.run(`${starButton}.click()`);
    await page.waitFor(`${starButton}.classList.contains('is-on')`, '星星亮了');
    assert.deepEqual(await page.run(titles), ['Alpha', '晚风', 'Neon Drift', '雾中灯塔'], '点了马上排到最前面');
    assert.equal(await page.run(text(`${rowOf(id('Alpha'))} .list-item-index`)), '1', '序号跟着从上往下数');
    await page.click('[data-act="sort"]');
    await page.click('[data-sort="dur"]');
    assert.deepEqual(await page.run(titles), ['Alpha', '雾中灯塔', '晚风', 'Neon Drift'], '按时长排，星标的还在最前，其余的按时长');
    await page.click('[data-act="sort"]');
    await page.click('[data-sort="date"]');
    await page.run(`${starButton}.click()`);
    await page.waitFor(`!${starButton}.classList.contains('is-on')`, '星星灭了');
    assert.deepEqual(await page.run(titles), ['晚风', 'Neon Drift', '雾中灯塔', 'Alpha'], '取消星标回到原来的位置');
  });

  test('点星标时换了歌的格子像翻牌一样滚一格：行是挪过去的，不重画（封面、波形不闪）；从它离开的那一格滚到它落下的那一格，'
    + '滚完收走旧的样子，它落下后亮一下；系统要求减少动态效果时直接排好', async () => {
    const row = (t) => `document.querySelector('${rowOf(id(t))}')`;
    const starButton = `${row('Alpha')}.querySelector('[data-act="star"]')`;
    await page.reduceMotion(false);
    await page.run(`(() => {                                       // 记下页面让谁动了、排在第几个动：只看页面上发生了什么
      window.rolled = [];
      const animate = Element.prototype.animate;
      Element.prototype.animate = function (keyframes, options) {
        rolled.push({ who: this.dataset.id || (this.classList.contains('is-ghost') ? '旧的样子' : '?'), delay: options?.delay || 0 });
        return animate.call(this, keyframes, options);
      };
      window.marked = new Set();                                  // 谁挂上过「弹一下」「落下亮一下」（挂一会儿就摘，所以一直看着）
      new MutationObserver((list) => list.forEach((m) => ['is-popping', 'is-landing'].forEach((c) => m.target.classList.contains(c)
        && marked.add(c + ' ' + (m.target.closest('.list-item')?.dataset.id || '')))))
        .observe(document.querySelector('#list'), { subtree: true, attributes: true, attributeFilter: ['class'] });
      window.before = { alpha: ${row('Alpha')}, wind: ${row('晚风')} };
    })()`);
    await page.run(`${starButton}.click()`);
    await page.waitFor(`${starButton}.classList.contains('is-on')`, '星星亮了');
    await page.waitFor(`marked.has('is-popping ${id('Alpha')}')`, '星星弹一下');
    assert.deepEqual(await page.run(titles), ['Alpha', '晚风', 'Neon Drift', '雾中灯塔']);
    assert.equal(await page.run(`before.alpha === ${row('Alpha')} && before.wind === ${row('晚风')}`), true, '还是原来那一行，挪过去的');
    const rolled = await page.run('rolled');
    const order = rolled.filter((r) => !['旧的样子', '?'].includes(r.who)).sort((a, b) => a.delay - b.delay).map((r) => r.who);
    assert.deepEqual(order, [id('雾中灯塔'), id('Neon Drift'), id('晚风'), id('Alpha')], '四格都换了歌，从 Alpha 原来那一格滚到最前面');
    assert.equal(rolled.filter((r) => r.who === '旧的样子').length, 4, '每一格原来那首的样子滚出去');
    assert.equal(await page.run(`document.querySelector('#list .is-ghost')?.inert`), true, '旧的样子点不到');
    await page.waitFor(`!document.querySelector('#list .is-ghost')`, '滚完收走旧的样子');
    await page.waitFor(`marked.has('is-landing ${id('Alpha')}')`, 'Alpha 落下后亮一下');
    await page.waitFor(`!document.querySelector('#list .is-landing, #list .is-popping')`, '亮完、弹完摘掉');

    await page.reduceMotion(true);
    await page.run('rolled.length = 0');
    await page.run(`${starButton}.click()`);
    await page.waitFor(`!${starButton}.classList.contains('is-on')`, '星星灭了');
    assert.deepEqual(await page.run(titles), ['晚风', 'Neon Drift', '雾中灯塔', 'Alpha'], '取消星标回到原位');
    assert.deepEqual(await page.run('rolled'), [], '减少动态效果：不滚，直接排好');
    assert.equal(await page.run(`!document.querySelector('#list .is-ghost, #list .is-dropping')`), true, '也不留旧的样子、星星不缩');
    await page.reduceMotion(false);
  });

  test('新建情绪：没有情绪时有说明；点 + 出输入框，按 Esc 放弃不会建，回车才建好', async () => {
    assert.match(await page.run(text('.app-sidebar-hint')), /新建一个情绪/);
    await page.click('[data-act="new-mood"]');
    await page.type('.nav-item-input input', '紧张');
    await page.key('Escape');
    assert.equal(await page.run(`!!document.querySelector('.nav-item-input')`), false, '输入框收起');
    assert.equal(await page.run(`document.querySelectorAll('${MOOD}').length`), 0, '按 Esc 不会建');
    await page.click('[data-act="new-mood"]');
    await page.type('.nav-item-input input', '治愈');
    await page.key('Enter');
    await page.waitFor(`${text(`${MOOD} .nav-item-label`)} === '治愈'`, '情绪建好了');
    assert.equal(await page.run(text(`${MOOD} .nav-item-count`)), '0');
    assert.deepEqual((await library()).moods.map((m) => m.name), ['治愈'], '服务记下了');
  });

  test('右键菜单把歌放进情绪：标签出现、数目跟着变；把歌拖到情绪上也行', async () => {
    await rightClick(page, `${rowOf(id('晚风'))} .list-item-text`);
    await page.waitFor(`document.querySelector('.menu.is-context')`, '右键菜单');
    assert.equal(await page.run(menuChecked('治愈')), 'false');
    await page.run(menuPick('治愈'));
    await page.waitFor(`${text(`${rowOf(id('晚风'))} .mood-tag`)} === '治愈'`, '这首出了标签');
    assert.equal(await page.run(`!!document.querySelector('.menu.is-context')`), false, '选完菜单收起');
    assert.equal(await page.run(text(`${MOOD} .nav-item-count`)), '1');
    await page.run(dragTo(rowOf(id('Neon Drift')), MOOD));
    await page.waitFor(`${text(`${MOOD} .nav-item-count`)} === '2'`, '拖上去也放进了');
    assert.equal(await page.run(`!!document.querySelector('.is-drop-target')`), false, '放下后情绪不再亮着');
    const { songs } = await library();
    assert.deepEqual(songs.filter((s) => s.moods.length).map((s) => s.id).sort(), [id('Neon Drift'), id('晚风')].sort(), '服务记下了');
  });

  test('拖到剪映、访达：带着按住那首的音频文件，文件名照曲库；选中几首拖，带的是按住的那首', async () => {
    const download = (title) => `application/octet-stream:a.wav:${server.url}/audio/${encodeURIComponent(id(title))}`;
    assert.equal(await page.run(dragData(rowOf(id('晚风')), 'DownloadURL')), download('晚风'));
    await page.key('Escape');                                       // 上一条右键时选中了晚风；再点已单独选中的那首会取消，先清掉
    await page.waitFor(`!document.querySelector('#list .list-item.is-selected')`, '没有选中的');
    const one = await page.center(`${rowOf(id('晚风'))} .list-item-text`), two = await page.center(`${rowOf(id('雾中灯塔'))} .list-item-text`);
    await page.clickAt(one.x, one.y);
    await page.clickAt(two.x, two.y, 'left', 4);                    // 按着 ⌘ 点：再选一首
    await page.waitFor(`document.querySelectorAll('#list .list-item.is-selected').length === 2`, '选中了两首');
    assert.equal(await page.run(dragData(rowOf(id('雾中灯塔')), 'DownloadURL')), download('雾中灯塔'));
    await page.key('Escape');
    await page.waitFor(`!document.querySelector('#list .list-item.is-selected')`, '取消选中');
  });

  test('点情绪只看放进去的歌；双击改名，标题和标签跟着改', async () => {
    await page.click(MOOD);
    assert.equal(await page.run(text('h1')), '治愈');
    assert.deepEqual(await page.run(titles), ['晚风', 'Neon Drift']);
    await page.run(`document.querySelector('${MOOD}').dispatchEvent(new MouseEvent('dblclick', { bubbles: true }))`);
    assert.equal(await page.run(`document.querySelector('.nav-item-input input').value`), '治愈', '输入框里是原来的名字');
    await page.type('.nav-item-input input', '安静');
    await page.key('Enter');
    await page.waitFor(`${text(`${MOOD} .nav-item-label`)} === '安静'`, '输入框收起、左边是新名字');   // 先改标题，输入框随后才收起
    assert.equal(await page.run(text('h1')), '安静', '标题跟着改名');
    assert.equal(await page.run(text(`${rowOf(id('晚风'))} .mood-tag`)), '安静');
  });

  test('重名不让建：说一句原因，输入框留着；按 Esc 放弃', async () => {
    await page.click('[data-act="new-mood"]');
    await page.type('.nav-item-input input', '安静');
    await page.key('Enter');
    await page.waitFor(toastSays('已经有叫「安静」的情绪了'), '说明重名');
    assert.equal(await page.run(`!!document.querySelector('.nav-item-input')`), true, '输入框还在');
    await page.key('Escape');
    assert.equal(await page.run(`document.querySelectorAll('${MOOD}').length`), 1);
  });

  test('右键菜单把歌拿出情绪：正看着的这个情绪里就不再列它', async () => {
    await rightClick(page, `${rowOf(id('晚风'))} .list-item-text`);
    await page.waitFor(`document.querySelector('.menu.is-context')`, '右键菜单');
    assert.equal(await page.run(menuChecked('安静')), 'true', '在这个情绪里的打着勾');
    await page.run(menuPick('安静'));
    await page.waitFor(`${titles}.length === 1`, '拿出来了');
    assert.deepEqual(await page.run(titles), ['Neon Drift']);
    assert.equal(await page.run(text(`${MOOD} .nav-item-count`)), '1');
  });

  test('删除情绪：先问一句；歌不会被删，回到全部歌曲', async () => {
    await rightClick(page, MOOD);
    await page.waitFor(`document.querySelector('.menu.is-context')`, '情绪的右键菜单');
    await page.run(menuPick('删除情绪…'));
    await page.waitFor(`document.querySelector('.dialog')`, '确认框');
    assert.equal(await page.run(text('.dialog-title')), '删除情绪「安静」？');
    assert.match(await page.run(text('.dialog-detail')), /1 首歌不会被删/);
    await page.click('.dialog [data-answer="yes"]');
    await page.waitFor(`!document.querySelector('${MOOD}')`, '情绪没了');
    assert.equal(await page.run(text('h1')), '全部歌曲');
    assert.equal((await page.run(titles)).length, 4, '歌都还在');
    const lib = await library();
    assert.deepEqual(lib.moods, []);
    assert.equal(lib.songs.length, 4);
    assert.ok(lib.songs.every((s) => !s.moods.length), '歌不再归在删掉的情绪里');
  });

  test('窗口窄、按钮收起时：加了星标、在比较区里的，时长左边留小图标；宽的时候不留', async () => {
    const markShown = (title, mark) => `(document.querySelector('${rowOf(id(title))} [data-mark="${mark}"]')?.getBoundingClientRect().width > 0)`;
    const press = (title, act) => page.run(`document.querySelector('${rowOf(id(title))} [data-act="${act}"]').click()`);
    await page.mouse('mouseMoved', 4, 890);                          // 鼠标停在左下角，不压在哪首上（压着时小图标让开）
    await page.resize(1024);
    await page.waitFor(`getComputedStyle(document.querySelector('${rowOf(id('Alpha'))} .list-item-actions')).position === 'absolute'`, '按钮收起');
    await press('Alpha', 'star');
    await press('Neon Drift', 'cmp');
    await page.waitFor(`${markShown('Alpha', 'star')} && ${markShown('Neon Drift', 'cmp')}`, '星标、比较的小图标出来');
    assert.equal(await page.run(markShown('Alpha', 'cmp')), false, '没放进比较区的不出比较的小图标');
    assert.equal(await page.run(markShown('Neon Drift', 'star')), false, '没加星标的不出星标的小图标');
    assert.equal(await page.run(markShown('晚风', 'star')), false);
    await press('Alpha', 'star');
    await page.waitFor(`!${markShown('Alpha', 'star')}`, '取消星标，小图标跟着没了');
    await page.resize(1440);
    await page.waitFor(`getComputedStyle(document.querySelector('${rowOf(id('Alpha'))} .list-item-actions')).position !== 'absolute'`, '按钮回到一列');
    assert.equal(await page.run(markShown('Neon Drift', 'cmp')), false, '宽的时候按钮本来就亮着，不另留小图标');
    await press('Neon Drift', 'cmp');
  });

  test('页面上没有没接住的脚本错误', () => {
    assert.deepEqual(page.errors, []);
  });
});

describe('新页面：滚到最底点星标', { skip }, () => {
  test('列表滚到最底、焦点在这一首的按钮上时点星标，列表停在原处，不往上跳一行', async () => {
    const songs = Array.from({ length: 30 }, (_, i) => ({ title: `第 ${i + 1} 首`, dur: 5, added: daysAgo(i) }));
    const last = songId(songs, '第 30 首'), star = `document.querySelector('${rowOf(last)} [data-act="star"]')`;
    const server = await startServer(songs);
    const page = await openPage({ width: 1280, height: 600 });
    try {
      await page.goto(`${server.url}/`);
      await page.waitFor(loaded, '列表画出来');
      const bottom = await page.run(`(() => { const l = document.querySelector('#list'); l.scrollTop = l.scrollHeight; return l.scrollTop; })()`);
      assert.ok(bottom > 0, '列表要长到能滚');
      await page.run(`${star}.focus(); ${star}.click()`);       // 用鼠标点按钮也会让它拿到焦点
      await page.waitFor(`${star}.classList.contains('is-on')`, '星星亮了');
      assert.equal(await page.run(`document.querySelector('#list').scrollTop`), bottom, '还停在最底');
    } finally {
      await page.close();
      await server.stop();
    }
  });
});
