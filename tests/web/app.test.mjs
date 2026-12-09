/* 在 Mac App 里打开（规格-05）：App 一打开页面就给 <html> 加 is-app、写上窗口最上面那一条的高，留好跟 App 说话的通道（hisound）。
   这里在无头 Chrome 里照样往页面里放这几样（和 app/Sources/hiSound/PageView.swift 放的一样），看页面怎么配合 App：
   让开最上面那一条；拖歌时告诉 App 拖的是哪几首（App 把原文件拖出去）；拖着自己的歌回到窗口，不当成从访达拖文件进来添加。 */
import assert from 'node:assert/strict';
import { after, before, describe, test } from 'node:test';
import { openPage, skipWithoutChrome, startServer } from './harness.mjs';
import { dragData, loaded, rowOf, songId, text } from './selectors.mjs';

const skip = skipWithoutChrome();
const SONGS = [{ title: '晚风', artist: '林间小屋' }, { title: '雾中灯塔', artist: '' }, { title: 'Neon Drift', artist: 'Polar Youth' }];
const id = (title) => songId(SONGS, title);
const TITLEBAR = 28;
// App 放的时机是「<html> 有了、别的还没开始」；Chrome 这里放得更早，那时 <html> 还没有，等它出来再加
const IN_APP = `window.__told = [];
  window.webkit = { messageHandlers: { hisound: { postMessage: (m) => window.__told.push(JSON.parse(JSON.stringify(m))) } } };
  const mark = () => {
    document.documentElement.classList.add('is-app');
    document.documentElement.style.setProperty('--app-titlebar-height', '${TITLEBAR}px');
  };
  if (document.documentElement) mark();
  else new MutationObserver((_, watch) => { if (document.documentElement) { watch.disconnect(); mark(); } }).observe(document, { childList: true });`;
const MOOD = '.app-moods [data-mood]';
const top = (selector) => `document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect().top`;
const overlayShown = `document.querySelector('.import-drop').classList.contains('is-shown')`;

/** 从 from 开始拖歌，拖回窗口里，放到 to 上。App 把拖的东西换成了原文件，所以拖回窗口时页面看到的是文件。
    回：拖过页面空白处时「松手添加到曲库」那层出没出来。不发 dragend（放下后那一行常被换掉，dragend 传不过来）。 */
const dragOwnSongsBack = (from, to) => `(() => {
  const dt = new DataTransfer(), a = document.querySelector(${JSON.stringify(from)}), b = document.querySelector(${JSON.stringify(to)});
  const fire = (el, type) => el.dispatchEvent(new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer: dt }));
  fire(a, 'dragstart');
  dt.items.add(new File(['原文件'], 'a.wav'));
  fire(document.body, 'dragenter');
  fire(document.body, 'dragover');
  const shown = ${overlayShown};
  fire(b, 'dragenter');
  fire(b, 'dragover');
  fire(b, 'drop');
  return shown;
})()`;

/** 从访达拖一个文件进窗口（不放下）：回那层出没出来，然后拖出去。 */
const fileFromFinder = `(() => {
  const dt = new DataTransfer();
  dt.items.add(new File(['新歌'], '新歌.mp3'));
  document.body.dispatchEvent(new DragEvent('dragenter', { bubbles: true, cancelable: true, dataTransfer: dt }));
  const shown = ${overlayShown};
  const layer = document.querySelector('.import-drop');
  layer.dispatchEvent(new DragEvent('dragleave', { bubbles: true, cancelable: true, dataTransfer: dt }));
  return shown;
})()`;

describe('在 Mac App 里打开', { skip }, () => {
  let server, page;
  before(async () => {
    server = await startServer(SONGS);
    const res = await fetch(`${server.url}/api/moods`, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: server.url },
      body: JSON.stringify({ action: 'create', name: '治愈' }) });                  // 拖歌要有个情绪可放
    assert.ok(res.ok, `新建情绪 ${res.status}`);
    page = await openPage({ width: 1280, height: 800 });
    await page.beforeLoad(IN_APP);
    await page.goto(`${server.url}/`);
    await page.waitFor(loaded, '列表画出来');
  });
  after(async () => {
    await page?.close();
    await server?.stop();
  });

  test('让开窗口最上面那一条（红黄绿三个圆钮在那里）：左边栏和右边整块往下挪，底下照样贴着窗口', async () => {
    assert.equal(await page.run(`document.documentElement.classList.contains('is-app')`), true, '页面知道自己在 App 里');
    assert.equal(await page.run(top('.app-topbar')), TITLEBAR, '顶栏从那一条下面开始');
    // 留白（令牌 --spacing-md）：在浏览器里品牌那一行离顶、比较区离底都是它；在 App 里品牌再往下挪那一条，比较区不动
    const margin = await page.run(`parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--spacing-md'))`);
    assert.equal(await page.run(top('.app-sidebar .brand')), margin + TITLEBAR);
    const bottom = await page.run(`document.querySelector('.compare-dock').getBoundingClientRect().bottom`);
    assert.equal(bottom, 800 - margin, '比较区还是贴着窗口底（留白照旧），没被挤出窗口');
    assert.equal(await page.run(`document.documentElement.scrollHeight`), 800, '整页没多出来要滚的');
  });

  test('拖歌：告诉 App 拖的是选中的哪几首，不带浏览器用的下载地址', async () => {
    const one = await page.center(`${rowOf(id('晚风'))} .list-item-text`), two = await page.center(`${rowOf(id('雾中灯塔'))} .list-item-text`);
    await page.clickAt(one.x, one.y);
    await page.clickAt(two.x, two.y, 'left', 4);                    // 按着 ⌘ 点：再选一首
    await page.waitFor(`document.querySelectorAll('#list .list-item.is-selected').length === 2`, '选中了两首');
    assert.equal(await page.run(dragData(rowOf(id('雾中灯塔')), 'DownloadURL')), '', 'App 里不用浏览器那种拖出一个副本');
    const told = await page.run('window.__told');
    assert.equal(told.length, 1);
    assert.deepEqual({ ...told[0], ids: [...told[0].ids].sort() }, { type: 'drag', ids: [id('晚风'), id('雾中灯塔')].sort() });
    await page.key('Escape');
    await page.waitFor(`!document.querySelector('#list .list-item.is-selected')`, '取消选中');
  });

  test('拖着自己的歌回到窗口：不出「松手添加到曲库」，放到情绪上照样归类；放下以后从访达拖文件进来照常', async () => {
    const count = text(`${MOOD} .nav-item-count`), before = await page.run(count);
    assert.equal(await page.run(dragOwnSongsBack(rowOf(id('Neon Drift')), MOOD)), false, '拖着自己的歌经过页面，不当成要添加文件');
    await page.waitFor(`${count} === '${Number(before || 0) + 1}'`, '放进了这个情绪');
    assert.equal(await page.run(`!!document.querySelector('.import-dialog')`), false, '没打开添加音乐');
    await page.waitFor(fileFromFinder, '放下以后，从访达拖文件进来又会出那一层');
  });
});
