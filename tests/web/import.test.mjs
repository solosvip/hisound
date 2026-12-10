/* 添加音乐（工单-019、020，规格-03）：顶栏「添加音乐」、从访达把音频文件拖进窗口、点「剪映缓存」找新歌，认好后勾上的加进曲库。
   用假曲库起服务，认歌用查表的假识别（不联网），在无头 Chrome 里打开真页面操作，读页面上显示的东西，也问服务曲库里有了什么。 */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { after, before, describe, test } from 'node:test';
import { openPage, skipWithoutChrome, solidPng, startServer } from './harness.mjs';
import { loaded, songId, text, titles } from './selectors.mjs';

const skip = skipWithoutChrome();
const SONGS = [{ title: '老歌', artist: '旧人' }];
const sha = (content) => createHash('sha256').update(content).digest('hex');
const SHAZAM = {
  [sha('dropped-song')]: { title: '晚风', artist: '林间小屋', album: '远行', cover: solidPng([200, 30, 40]).toString('base64'), dur: 200 },
  [sha('jianying-song')]: { title: '山海', artist: '林夕岚', dur: 180 },
};
const DIALOG = '.import-dialog';
const open = `!!document.querySelector('${DIALOG}')`;
const row = (words) => `[...document.querySelectorAll('${DIALOG} .import-item')].find((r) => r.textContent.includes(${JSON.stringify(words)}))`;
const settled = `(document.querySelectorAll('${DIALOG} .import-item').length > 0 && !document.querySelector('${DIALOG} .import-item.is-working'))`;
const addLabel = text(`${DIALOG} [data-act="add"]`);

/** 在页面里发一次拖放事件（浏览器从访达拖文件进来时发的那种）。files 是 [[文件名, 内容文字]]；plain 给了就是从页面里拖字，不是文件；
    on 是发在哪个元素上（默认 body）。 */
const drag = (kind, files, plain, on = 'document.body') => `(() => {
  const dt = new DataTransfer();
  ${JSON.stringify(files)}.forEach(([name, content]) => dt.items.add(new File([content], name)));
  ${plain ? `dt.setData('text/plain', ${JSON.stringify(plain)});` : ''}
  ${on}.dispatchEvent(new DragEvent(${JSON.stringify(kind)}, { bubbles: true, cancelable: true, dataTransfer: dt }));
})()`;

describe('新页面：添加音乐', { skip }, () => {
  let server, page;
  const library = async () => (await (await fetch(`${server.url}/api/songs`)).json()).songs;
  const openImport = async () => {
    await page.click('.app-topbar [data-act="add"]');
    await page.waitFor(open, '添加音乐框打开');
  };
  const close = async () => {
    await page.key('Escape');
    await page.waitFor(`!${open}`, '框关上');
  };
  before(async () => {
    server = await startServer(SONGS, { shazam: SHAZAM, jianying: { '9f8e7d6c5b4a.mp3': 'jianying-song' } });
    page = await openPage();
    await page.goto(`${server.url}/`);
    await page.waitFor(loaded, '列表画出来');
  });
  after(async () => {
    await page?.close();
    await server?.stop();
  });

  test('顶栏「添加音乐」打开框：头上小字和宋体标题，一大块虚线落点；没有能加的时「加进曲库」按不了；Esc、右上角 ✕ 都能关', async () => {
    await openImport();
    assert.deepEqual(await page.run(`[...document.querySelectorAll('${DIALOG} .dialog-head > div')].map((e) => e.textContent)`), ['IMPORT · 导入', '添加音乐']);
    assert.equal(await page.run(`document.querySelector('${DIALOG} .import-drop-zone').classList.contains('is-compact')`), false, '没有歌时落点是大块的');
    assert.equal(await page.run(text(`${DIALOG} .import-drop-title`)), '把音频文件拖到这里，或点击选择');
    assert.equal(await page.run(`document.querySelector('${DIALOG} .import-list').hidden`), true);
    assert.equal(await page.run(`document.querySelector('${DIALOG} .import-hint').hidden`), true, '还没有没认出来的歌，不提 QQ 音乐');
    assert.equal(await page.run(`document.querySelector('${DIALOG} [data-act="add"]').disabled`), true);
    await close();
    await openImport();
    await page.click(`${DIALOG} .dialog-head [data-act="close"]`);
    await page.waitFor(`!${open}`, '点 ✕ 框关上');
  });

  test('框里按 Tab 转一圈：从最后一个能点的（剪映缓存）再按 Tab 回到右上角的 ✕，不卡在藏起来的选文件框上', async () => {
    await openImport();
    await page.run(`document.querySelector('${DIALOG} [data-act="jianying"]').focus()`);
    await page.key('Tab');
    assert.equal(await page.run(`document.activeElement.dataset.act`), 'close');
    await close();
  });

  test('拖文件进窗口才盖上「松手添加到曲库」；从页面里拖字、拖歌不盖', async () => {
    const shown = `document.querySelector('.import-drop').classList.contains('is-shown')`;
    await page.run(drag('dragenter', [], '晚风'));
    assert.equal(await page.run(shown), false);
    await page.run(drag('dragenter', [['a.mp3', 'x']]));
    assert.equal(await page.run(shown), true);
    await page.run(drag('dragleave', [['a.mp3', 'x']]));
    assert.equal(await page.run(shown), true, '盖出来那一刻底下的元素会收到离开：不算拖出窗口');
    await page.run(drag('dragleave', [['a.mp3', 'x']], '', `document.querySelector('.import-drop')`));
    assert.equal(await page.run(shown), false, '从盖住整个窗口的这层上离开，才是拖出了窗口');
  });

  test('拖进来的歌认好了：认出来的打勾，没认出来的填了歌名自动打勾，加进曲库后列表里马上有', async () => {
    await page.run(drag('drop', [['下载的歌.mp3', 'dropped-song'], ['不知道.mp3', 'mystery-song'], ['说明.txt', 'hello']]));
    await page.waitFor(open, '松手就打开添加音乐框');
    assert.match(await page.run(text(`${DIALOG} .error-message`)), /「说明\.txt」不是音频文件/);
    await page.waitFor(settled, '两首都认完', 10000);
    assert.equal(await page.run(`${row('晚风')}.querySelector('.checkbox input').checked`), true);
    assert.match(await page.run(`${row('晚风')}.textContent`), /林间小屋 · 远行/);
    assert.equal(await page.run(`document.querySelector('${DIALOG} .import-drop-zone').classList.contains('is-compact')`), true, '有歌以后落点收成一条');
    assert.match(await page.run(text(`${DIALOG} .import-hint:not([hidden])`)), /QQ 音乐的「听歌识曲」/, '有没认出来的歌，提示用 QQ 音乐认');
    const unknownBox = `${row('不知道.mp3')}.querySelector('.checkbox input')`;
    assert.deepEqual(await page.run(`[${unknownBox}.checked, ${unknownBox}.disabled]`), [false, true], '没认出来的没填歌名勾不上');
    assert.equal(await page.run(addLabel), '加进曲库（1 首）');
    assert.equal(await page.run(text(`${DIALOG} .import-progress`)), '认出 1 首');
    await page.type(`${DIALOG} .import-item input[name="title"]`, '雨后的公园');
    assert.deepEqual(await page.run(`[${unknownBox}.checked, ${unknownBox}.disabled]`), [true, false], '填了歌名自动勾上');
    assert.equal(await page.run(addLabel), '加进曲库（2 首）');
    await page.click(`${DIALOG} [data-act="add"]`);
    await page.waitFor(`!${open}`, '加完框关上', 10000);
    await page.waitFor(`${titles}.includes('雨后的公园')`, '列表里有了新歌');
    assert.ok((await page.run(titles)).includes('晚风'));
    assert.equal(await page.run(text('.toast')), '加进曲库 2 首');
    const songs = await library();
    assert.deepEqual(songs.map((s) => s.title).sort(), ['晚风', '老歌', '雨后的公园'].sort());
  });

  test('曲库里已经有的：灰掉、不能勾，说和哪首是同一首', async () => {
    await openImport();
    await page.click(`${DIALOG} [data-act="clear"]`);
    await page.run(`(async () => {                         // 曲库里「老歌」的音频原样拿来，换个文件名拖进来
      const dt = new DataTransfer(), audio = await (await fetch('/audio/${encodeURIComponent(songId(SONGS, '老歌'))}')).arrayBuffer();
      dt.items.add(new File([audio], '换了名字.wav'));
      document.body.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: dt }));
    })()`);
    await page.waitFor(settled, '认完', 10000);
    const box = `${row('换了名字.wav')}.querySelector('.checkbox input')`;
    assert.equal(await page.run(`${box}.disabled`), true);
    assert.match(await page.run(`${row('换了名字.wav')}.textContent`), /和曲库里的「001 老歌」是同一首/);
    await close();
  });

  test('点「剪映缓存」找新歌：列出曲库还没有的；取消勾选就不加；加过的再找就说没有新歌', async () => {
    await openImport();
    await page.click(`${DIALOG} [data-act="clear"]`);
    await page.waitFor(`!document.querySelector('${DIALOG} .import-drop-zone').classList.contains('is-compact')`, '清空后回到大块的落点');
    await page.click(`${DIALOG} .import-drop-zone [data-act="jianying"]`);
    await page.waitFor(`${settled} && !!${row('山海')}`, '剪映里的新歌认出来了', 10000);
    await page.click(`${DIALOG} .import-item .checkbox input`);
    assert.equal(await page.run(addLabel), '加进曲库');
    assert.equal(await page.run(`document.querySelector('${DIALOG} [data-act="add"]').disabled`), true, '一首没勾就按不了');
    await page.click(`${DIALOG} .import-item .checkbox input`);
    await page.click(`${DIALOG} [data-act="add"]`);
    await page.waitFor(`!${open}`, '加完框关上', 10000);
    // 框一加完就关，提示要等列表重新读完才换上（读得早会读到上一条测试留下的「加进曲库 2 首」）
    await page.waitFor(`${text('.toast')} === '「山海」加进了曲库'`, '提示加进了「山海」');
    await openImport();
    await page.click(`${DIALOG} [data-act="clear"]`);
    await page.click(`${DIALOG} [data-act="jianying"]`);
    await page.waitFor(`${text(`${DIALOG} .import-progress`)} === '剪映缓存里没有曲库还没有的歌'`, '说没有新歌');
    assert.doesNotMatch(await page.run(text(`${DIALOG} .dialog-actions`)), /原文件不动/, '脚上只说一句，不和「原文件不动」挤在一起');
    await close();
  });
});
