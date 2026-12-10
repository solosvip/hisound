/* 在 Mac App 里打开（规格-05）：App 一打开页面就给 <html> 加 is-app、写上窗口最上面那一条的高，留好跟 App 说话的通道（hisound）。
   这里在无头 Chrome 里照样往页面里放这几样（和 app/Sources/hiSound/PageView.swift 放的一样），看页面怎么配合 App：
   让开最上面那一条；拖歌时告诉 App 拖的是哪几首（App 把原文件拖出去）；拖着自己的歌回到窗口，不当成从访达拖文件进来添加；
   设置框（左边栏底下的齿轮、菜单「设置…」）：显示曲库和音效库，换、在访达中显示交给 App（音效库换好由服务马上换过去）。 */
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { join } from 'node:path';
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
const right = (selector) => `document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect().right`;
const SETTINGS_OPEN = `!!document.querySelector('.settings-dialog')`;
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

  test('设置：左边栏底下的齿轮打开设置框，写着现在用的曲库；「更换…」「在访达中显示」交给 App 去做，「完成」关框', async () => {
    const gear = '.app-sidebar-foot [data-act="settings"]';
    assert.equal(await page.run(right(gear)), await page.run(right('[data-act="new-mood"]')), '齿轮和上面情绪那一行的「+」在同一列');
    const { library } = await (await fetch(`${server.url}/api/settings`)).json();
    await page.run('window.__told = []');
    await page.click(gear);
    await page.waitFor(SETTINGS_OPEN, '设置框打开');
    assert.deepEqual([await page.run(text('.settings-folder-name')), await page.run(text('.settings-folder-path'))], ['lib', library],
      '文件夹名和它在哪（假曲库在临时文件夹的 lib 里）');
    await page.click('.settings-dialog [data-act="change"]');
    await page.click('.settings-dialog [data-act="reveal"]');
    assert.deepEqual(await page.run('window.__told'), [{ type: 'chooseLibrary' }, { type: 'revealLibrary' }]);
    await page.click('.settings-dialog [data-act="done"]');
    await page.waitFor(`!${SETTINGS_OPEN}`, '点「完成」关上');
  });

  test('设置：下面一段是音效库，默认是曲库旁边的「音效」；「更换…」交给 App 选，App 选好交回来，服务换过去、框里写上新位置', async () => {
    const { sfxLibrary } = await (await fetch(`${server.url}/api/settings`)).json();
    const SFX_PART = '.settings-section[data-key="sfxLibrary"]';
    await page.run('window.__told = []');
    await page.click('.app-sidebar-foot [data-act="settings"]');
    await page.waitFor(SETTINGS_OPEN, '设置框打开');
    assert.deepEqual([await page.run(text(`${SFX_PART} .settings-folder-name`)), await page.run(text(`${SFX_PART} .settings-folder-path`))],
      ['音效', sfxLibrary]);
    await page.click(`${SFX_PART} [data-act="change"]`);
    assert.deepEqual(await page.run('window.__told'), [{ type: 'chooseSfxLibrary' }]);
    const other = mkdtempSync(join(tmpdir(), 'hisound-sfx-'));         // App 选的：一个确实在的空文件夹
    const shown = other.startsWith(`${homedir()}/`) ? `~${other.slice(homedir().length)}` : other;   // 家目录写成 ~
    await page.run(`window.dispatchEvent(new CustomEvent('hisound:sfx-library', { detail: ${JSON.stringify(other)} }))`);
    await page.waitFor(`document.querySelector('${SFX_PART} .settings-folder-path').textContent === ${JSON.stringify(shown)}`, '框里写上新位置');
    assert.equal((await (await fetch(`${server.url}/api/settings`)).json()).sfxLibrary, shown, '服务换过去了');
    await page.click('.settings-dialog [data-act="done"]');
    await page.waitFor(`!${SETTINGS_OPEN}`, '关上');
    rmSync(other, { recursive: true, force: true });
  });

  test('设置：菜单「hiSound › 设置…」（App 发来 hisound:settings）也打开它；别的框开着时不打开，免得关掉那边做到一半的事', async () => {
    const menu = `window.dispatchEvent(new Event('hisound:settings'))`;
    await page.run(menu);
    await page.waitFor(SETTINGS_OPEN, '菜单打开设置框');
    await page.key('Escape');
    await page.waitFor(`!document.querySelector('.dialog-scrim')`, 'Esc 关上');
    await page.click('.app-topbar [data-act="add"]');
    await page.waitFor(`!!document.querySelector('.import-dialog')`, '添加音乐框开着');
    await page.run(menu);
    await new Promise((resolve) => setTimeout(resolve, 300));
    assert.deepEqual(await page.run(`[${SETTINGS_OPEN}, !!document.querySelector('.import-dialog')]`), [false, true]);
    await page.key('Escape');
    await page.waitFor(`!document.querySelector('.dialog-scrim')`, '关上添加音乐框');
  });
});
