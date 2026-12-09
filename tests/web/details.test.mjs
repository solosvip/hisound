/* 详情框（工单-017，规格-02）：右键一首打开，改歌名、歌手、专辑，保存后列表马上变；取消什么都不变；歌名不能空；能恢复识别时的详情。
   用假曲库起服务，在无头 Chrome 里打开真页面操作，读页面上显示的东西，也问服务存下了什么。 */
import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { openPage, skipWithoutChrome, startServer } from './harness.mjs';
import { daysAgo, loaded, menuPick, rightClick, rowOf, songId, text, titles } from './selectors.mjs';

const skip = skipWithoutChrome();
const SONGS = [
  { title: '晚风', artist: '林间小屋', dur: 200, added: daysAgo(2) },
  { title: 'Neon Drift', artist: 'Polar Youth', dur: 120, added: daysAgo(10) },
  { title: '雾中灯塔', artist: '', dur: 300, added: daysAgo(40) },
];
const id = (title) => songId(SONGS, title);
const DIALOG = '.details-dialog';
const open = `!!document.querySelector(${JSON.stringify(DIALOG)})`;
const checked = `document.querySelector(${JSON.stringify(DIALOG)})?.dataset.checked === 'true'`;   // 打开后问过服务「改过没有」
const value = (name) => `document.querySelector('${DIALOG} input[name="${name}"]').value`;
const toastSays = (part) => `document.querySelector('.toast')?.textContent.includes(${JSON.stringify(part)})`;
const menuLabels = `[...document.querySelectorAll('.menu.is-context .menu-item')].map((b) => b.textContent.trim())`;

describe('新页面：详情框', { skip }, () => {
  let server, page;
  const stored = async (songTitle) => (await (await fetch(`${server.url}/api/songs`)).json()).songs.find((s) => s.id === id(songTitle));
  const openDetails = async (songTitle) => {
    await rightClick(page, `${rowOf(id(songTitle))} .list-item-text`);
    await page.run(menuPick('详情和封面…'));
    await page.waitFor(open, '详情框打开');
  };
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

  test('右键一首打开：框里是这首的歌名、歌手、专辑和只读的详情；焦点在歌名上；Esc 关掉', async () => {
    await openDetails('晚风');
    assert.deepEqual(await page.run(`[${value('title')}, ${value('artist')}, ${value('album')}]`), ['晚风', '林间小屋', '']);
    const meta = await page.run(text(`${DIALOG} .details-meta`));
    assert.match(meta, /3:20/, '时长');
    assert.match(meta, /a\.wav/, '文件名');
    assert.equal(await page.run(`document.activeElement.name`), 'title');
    assert.equal(await page.run(`!!document.querySelector('${DIALOG} [data-act="shuffle"]')`), false, '没开封面池就没有「换一张」');
    assert.equal(await page.run(`!!document.querySelector('${DIALOG} [data-act="pick"]')`), true, '自己的图照样能换');
    await page.waitFor(checked, '问过服务改没改过');
    assert.equal(await page.run(`document.querySelector('${DIALOG} [data-act="restore"]').hidden`), true, '没改过，不能恢复');
    await page.key('Escape');
    assert.equal(await page.run(open), false);
  });

  test('多选时右键菜单里没有「详情和封面…」', async () => {
    const first = await page.center(`${rowOf(id('晚风'))} .list-item-text`), second = await page.center(`${rowOf(id('Neon Drift'))} .list-item-text`);
    await page.clickAt(first.x, first.y);
    await page.clickAt(second.x, second.y, 'left', 8);             // 按着 Shift 点：连着选到这一首
    await rightClick(page, `${rowOf(id('Neon Drift'))} .list-item-text`);
    assert.ok(!(await page.run(menuLabels)).includes('详情和封面…'));
    await page.key('Escape');
    await page.key('Escape');                                      // 第二下取消选中
    await rightClick(page, `${rowOf(id('Neon Drift'))} .list-item-text`);
    assert.ok((await page.run(menuLabels)).includes('详情和封面…'), '只右键一首时有');
    await page.key('Escape');
  });

  test('改歌名、歌手、专辑，按回车保存：框关上，列表马上变，服务存下了', async () => {
    await openDetails('晚风');
    await page.type(`${DIALOG} input[name="title"]`, ' 晚风（现场版） ');
    await page.type(`${DIALOG} input[name="artist"]`, '小屋乐队');
    await page.type(`${DIALOG} input[name="album"]`, '夏夜');
    await page.key('Enter');
    await page.waitFor(`!${open}`, '保存后框关上');
    assert.ok((await page.run(titles)).includes('晚风（现场版）'), '首尾空格去掉');
    assert.equal(await page.run(text(`${rowOf(id('晚风'))} .list-item-artist`)), '小屋乐队');
    await page.waitFor(toastSays('改好了'), '提示条说改好了');
    const song = await stored('晚风');
    assert.deepEqual([song.title, song.artist, song.album], ['晚风（现场版）', '小屋乐队', '夏夜']);
  });

  test('点取消：什么都不变', async () => {
    await openDetails('晚风');
    await page.type(`${DIALOG} input[name="title"]`, '不该存下');
    await page.click(`${DIALOG} [data-act="cancel"]`);
    assert.equal(await page.run(open), false);
    assert.ok((await page.run(titles)).includes('晚风（现场版）'));
    assert.equal((await stored('晚风')).title, '晚风（现场版）');
  });

  test('歌名空着不让保存：框不关，说为什么，焦点回到歌名', async () => {
    await openDetails('Neon Drift');
    await page.type(`${DIALOG} input[name="title"]`, '   ');
    await page.click(`${DIALOG} [data-act="save"]`);
    assert.equal(await page.run(open), true);
    assert.equal(await page.run(text(`${DIALOG} .error-message`)), '歌名不能空着');
    assert.equal(await page.run(`document.querySelector('${DIALOG} [data-field="title"]').classList.contains('is-error')`), true);
    assert.equal(await page.run(`document.activeElement.name`), 'title');
    await page.key('Escape');
    assert.equal((await stored('Neon Drift')).title, 'Neon Drift');
  });

  test('什么都没改就按保存：框关上，不写曲库、不说改好了', async () => {
    await openDetails('雾中灯塔');
    await page.run(`document.querySelector('.toast').classList.remove('is-shown')`);
    await page.key('Enter');
    await page.waitFor(`!${open}`, '框关上');
    assert.equal(await page.run(`document.querySelector('.toast').classList.contains('is-shown')`), false);
    const res = await fetch(`${server.url}/api/details/${encodeURIComponent(id('雾中灯塔'))}`).then((r) => r.json());
    assert.equal(res.edited, false, '没写曲库，也就没有可恢复的');
  });

  test('保存时连不上服务：框不关，框里说为什么，改的字还在', async () => {
    await openDetails('雾中灯塔');
    await page.type(`${DIALOG} input[name="title"]`, '雾中灯塔（新）');
    await page.failRequests('/api/details');
    try {
      await page.click(`${DIALOG} [data-act="save"]`);
      await page.waitFor(`!document.querySelector('${DIALOG} .error-message').hidden`, '框里出错条');
    } finally {
      await page.failRequests('/api/details', false);
    }
    assert.match(await page.run(text(`${DIALOG} .error-message`)), /连不上/);
    assert.equal(await page.run(value('title')), '雾中灯塔（新）');
    assert.equal(await page.run(`document.querySelector('${DIALOG} [data-act="save"]').disabled`), false, '能再点保存');
    await page.key('Escape');
    assert.equal((await stored('雾中灯塔')).title, '雾中灯塔');
  });

  test('改过的歌能恢复识别时的详情；恢复以后不再显示这个键', async () => {
    await openDetails('晚风');
    await page.waitFor(`!document.querySelector('${DIALOG} [data-act="restore"]').hidden`, '改过的歌有恢复键');
    await page.click(`${DIALOG} [data-act="restore"]`);
    await page.waitFor(`!${open}`, '恢复后框关上');
    assert.ok((await page.run(titles)).includes('晚风'));
    await page.waitFor(toastSays('恢复成了识别时的详情'), '提示条说恢复了');
    const song = await stored('晚风');
    assert.deepEqual([song.title, song.artist, song.album], ['晚风', '林间小屋', '']);
    await openDetails('晚风');
    await page.waitFor(checked, '问过服务改没改过');
    assert.equal(await page.run(`document.querySelector('${DIALOG} [data-act="restore"]').hidden`), true);
    await page.key('Escape');
  });
});
