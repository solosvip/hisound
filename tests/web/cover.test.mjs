/* 详情框里换封面（工单-018，规格-02）：「换一张」从封面池挑、拖一张图片到大封面上，都是先预览、点保存才换；取消什么都不变。
   用假曲库（开着封面池）起服务，在无头 Chrome 里打开真页面操作，读页面上显示的东西，也问服务存下了什么。 */
import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { openPage, skipWithoutChrome, solidPng, startServer } from './harness.mjs';
import { loaded, menuPick, rightClick, rowOf, songId, text } from './selectors.mjs';

const skip = skipWithoutChrome();
const SONGS = [{ title: '晚风', artist: '林间小屋' }, { title: 'Neon Drift', artist: 'Polar Youth' }];
const POOL = [[200, 30, 40], [30, 160, 90], [40, 80, 220], [230, 200, 20]];
const id = (title) => songId(SONGS, title);
const DIALOG = '.details-dialog';
const open = `!!document.querySelector(${JSON.stringify(DIALOG)})`;
const previewing = `(!!document.querySelector('${DIALOG} .details-cover img[src^="/cover-image/"]')
  && !document.querySelector('${DIALOG} .details-cover').classList.contains('is-loading'))`;
const rowCover = (title) => `(document.querySelector('${rowOf(id(title))} .cover img')?.getAttribute('src') ?? null)`;

/** 在页面里把一个文件拖到大封面上放下（浏览器从访达拖进来时发的那几个事件）。bytes 是文件内容，type 是它的类型。 */
const dropFile = (bytes, name, type) => `(() => {
  const dt = new DataTransfer(), cover = document.querySelector('${DIALOG} .details-cover');
  dt.items.add(new File([new Uint8Array(${JSON.stringify([...bytes])})], ${JSON.stringify(name)}, { type: ${JSON.stringify(type)} }));
  for (const kind of ['dragenter', 'dragover', 'drop']) cover.dispatchEvent(new DragEvent(kind, { bubbles: true, cancelable: true, dataTransfer: dt }));
})()`;

describe('新页面：详情框里换封面', { skip }, () => {
  let server, page;
  const stored = async (title) => (await (await fetch(`${server.url}/api/songs`)).json()).songs.find((s) => s.id === id(title));
  const openDetails = async (title) => {
    await rightClick(page, `${rowOf(id(title))} .list-item-text`);
    await page.run(menuPick('详情和封面…'));
    await page.waitFor(open, '详情框打开');
  };
  before(async () => {
    server = await startServer(SONGS, { coverPool: POOL });
    for (const s of SONGS) await fetch(`${server.url}/cover/${encodeURIComponent(id(s.title))}`);   // 先分好封面，之后不会自己变
    page = await openPage();
    await page.goto(`${server.url}/`);
    await page.waitFor(loaded, '列表画出来');
  });
  after(async () => {
    await page?.close();
    await server?.stop();
  });

  test('换一张只是预览：点取消，这首的封面不变', async () => {
    const before = (await stored('晚风')).coverKey;
    assert.ok(before, '开着封面池，这首分到了一张');
    await openDetails('晚风');
    await page.click(`${DIALOG} [data-act="shuffle"]`);
    await page.waitFor(previewing, '框里换上了预览');
    await page.click(`${DIALOG} [data-act="cancel"]`);
    await page.waitFor(`!${open}`, '框关上');
    assert.equal((await stored('晚风')).coverKey, before);
    assert.equal(await page.run(rowCover('晚风')), `/thumb/${encodeURIComponent(id('晚风'))}?v=${before}`);
  });

  test('换一张后保存：列表里这首马上换成新封面，提示条说一声', async () => {
    const before = (await stored('晚风')).coverKey;
    await openDetails('晚风');
    await page.click(`${DIALOG} [data-act="shuffle"]`);
    await page.waitFor(previewing, '框里换上了预览');
    const picked = await page.run(`document.querySelector('${DIALOG} .details-cover img[src^="/cover-image/"]').getAttribute('src').split('/').pop()`);
    await page.click(`${DIALOG} [data-act="save"]`);
    await page.waitFor(`!${open}`, '框关上');
    const after = (await stored('晚风')).coverKey;
    assert.equal(after, picked, '换成框里预览的那张');
    assert.notEqual(after, before);
    await page.waitFor(`${rowCover('晚风')} === ${JSON.stringify(`/thumb/${encodeURIComponent(id('晚风'))}?v=${after}`)}`, '列表里的封面地址换了');
    assert.match(await page.run(text('.toast')), /换好了封面/);
  });

  test('同时改了歌名、换了封面，改歌名没成：封面也没换，框里说为什么', async () => {
    const before = (await stored('晚风')).coverKey;
    await openDetails('晚风');
    await page.type(`${DIALOG} input[name="title"]`, '晚风（新）');
    await page.click(`${DIALOG} [data-act="shuffle"]`);
    await page.waitFor(previewing, '框里换上了预览');
    await page.failRequests('/api/details');
    try {
      await page.click(`${DIALOG} [data-act="save"]`);
      await page.waitFor(`!document.querySelector('${DIALOG} .error-message').hidden`, '框里出错条');
    } finally {
      await page.failRequests('/api/details', false);
    }
    assert.equal((await stored('晚风')).coverKey, before, '先改字，改字没成就什么都没动');
    await page.key('Escape');
    await page.waitFor(`!${open}`, '框关上');
    assert.equal((await stored('晚风')).title, '晚风');
  });

  test('把一张图片拖到大封面上：先预览，保存后换上；不是图片就在框里说', async () => {
    await openDetails('Neon Drift');
    await page.run(dropFile(Buffer.from('just text'), '说明.txt', 'text/plain'));
    assert.match(await page.run(text(`${DIALOG} .error-message`)), /不是图片/);
    await page.run(dropFile(solidPng([9, 99, 199]), '我的图.png', 'image/png'));
    await page.waitFor(previewing, '框里换上了拖进来的图');
    assert.equal(await page.run(`document.querySelector('${DIALOG} .error-message').hidden`), true, '换上了就不再说错');
    await page.key('Enter');
    await page.waitFor(`!${open}`, '框关上');
    const song = await stored('Neon Drift');
    const res = await fetch(`${server.url}/cover/${encodeURIComponent(id('Neon Drift'))}`);
    assert.equal(res.headers.get('content-type'), 'image/jpeg', '存成了封面池里的副本');
    assert.equal(await page.run(rowCover('Neon Drift')), `/thumb/${encodeURIComponent(id('Neon Drift'))}?v=${song.coverKey}`);
  });
});
