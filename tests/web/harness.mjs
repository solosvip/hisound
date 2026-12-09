/* 页面测试的底座（规格-01「测试」，工单-005 建）：
   用假曲库起一个 hiSound 服务，开一个无头 Chrome，通过 Chrome 的调试接口打开真页面、像人一样操作、读出页面上显示的东西。
   只用 Node 自带的东西（GitHub 的 Mac 检查机上是 Node 24：自带 fetch、WebSocket、node:test），不装第三方包。 */
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { encode } from './png.mjs';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const PATIENCE = 15000;                                          // 跟 Chrome 要一样东西最多等多久；等不到就报是哪一步，不让测试一直卡着

/** promise 在 PATIENCE 内没结果就报错 what。 */
function patient(promise, what) {
  let timer;
  const late = new Promise((_, reject) => { timer = setTimeout(() => reject(new Error(`${what}：${PATIENCE / 1000} 秒没回应`)), PATIENCE); });
  return Promise.race([promise, late]).finally(() => clearTimeout(timer));
}

/** 这台电脑上的 Chrome；没有时是 undefined。可以用环境变量 CHROME_PATH 指定。 */
export const chromePath = [
  process.env.CHROME_PATH,
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing',
].find((p) => p && existsSync(p));

/** 检查机上必须有 Chrome（没有就让测试失败，不悄悄跳过）；自己电脑上没有就跳过。给 describe 的 skip 用。 */
export function skipWithoutChrome() {
  if (chromePath) return false;
  if (process.env.CI) throw new Error('检查机上找不到 Chrome，页面测试没法跑');
  return '这台电脑上没有 Chrome';
}

async function freePort() {
  const srv = createServer();
  await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  const { port } = srv.address();
  await new Promise((r) => srv.close(r));
  return port;
}

/** 一段没声音的 WAV（8000Hz、8 位、单声道），浏览器能真的放起来；最长 8 秒，免得假曲库太大。 */
function silentWav(seconds) {
  const rate = 8000, n = Math.round(rate * Math.min(seconds, 8)), b = Buffer.alloc(44 + n, 128);
  b.write('RIFF', 0);
  b.writeUInt32LE(36 + n, 4);
  b.write('WAVEfmt ', 8);
  b.writeUInt32LE(16, 16);
  b.writeUInt16LE(1, 20);                                          // 不压缩
  b.writeUInt16LE(1, 22);                                          // 单声道
  b.writeUInt32LE(rate, 24);
  b.writeUInt32LE(rate, 28);
  b.writeUInt16LE(1, 32);
  b.writeUInt16LE(8, 34);
  b.write('data', 36);
  b.writeUInt32LE(n, 40);
  return b;
}

/** 假曲库：每首一个文件夹，里面一段没声音的音频和「歌曲详情.json」；编号是文件夹名「001 歌名」。
    song：{ title, artist, dur（秒，要真的放到头就别超过 8）, added: '2026-12-08T10:00:00' } */
function makeLibrary(dir, songs) {
  songs.forEach((s, i) => {
    const folder = join(dir, `${String(i + 1).padStart(3, '0')} ${s.title}`);
    mkdirSync(folder);
    writeFileSync(join(folder, 'a.wav'), silentWav(s.dur ?? 180));
    const info = { 歌名: s.title, 歌手: s.artist ?? '', 音频文件: 'a.wav', 音频时长秒数: s.dur ?? 180, 识别时间: s.added ?? '2026-01-01T00:00:00' };
    writeFileSync(join(folder, '歌曲详情.json'), JSON.stringify(info));
  });
}

/** 删临时文件夹。Chrome 主进程退出后，它的子进程可能还在往资料夹里写一会儿：多试几次，还删不掉就留给系统清（不算测试失败）。 */
function removeTemp(dir) {
  try {
    rmSync(dir, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
  } catch { /* 系统的临时文件夹会自己清 */ }
}

async function stopProcess(proc) {
  if (proc.exitCode !== null || proc.signalCode !== null) return;
  proc.kill();
  await new Promise((r) => proc.once('exit', r));
}

/** 起一个服务进程，等它能回话：args(端口) 是 python 后面跟的命令，问 ready 这个地址回 200 就算起来了。
    端口刚查到空、起的时候被别人占了，服务会退出：换个端口再试。起不来时进程已经停掉。 */
async function launchServer(args, env, ready) {
  let log = '';
  for (let attempt = 0; attempt < 3; attempt++) {
    const port = await freePort();
    const proc = spawn(process.env.PYTHON || 'python3', args(port),
      { env: { ...env, HISOUND_PORT: String(port) }, stdio: ['ignore', 'ignore', 'pipe'] });
    log = '';
    proc.stderr.on('data', (d) => { log += d; });
    const url = `http://127.0.0.1:${port}`;
    for (let i = 0; i <= 100 && proc.exitCode === null; i++) {
      try {
        if ((await fetch(`${url}${ready}`)).ok) return { proc, url };
      } catch { /* 还没开始听 */ }
      await sleep(100);
    }
    await stopProcess(proc);
  }
  throw new Error(`服务起不来：${log}`);
}

/** 一张 size×size 的纯色 PNG，rgb 是 [红, 绿, 蓝]。 */
export function solidPng(rgb, size = 8) {
  const data = Buffer.alloc(size * size * 4);
  for (let i = 0; i < size * size; i++) data.set([...rgb, 255], i * 4);
  return encode({ width: size, height: size, data });
}

/** 用假曲库起一个服务。coverPool：[[红, 绿, 蓝], …] 时开着封面池，池里放这几张纯色小图。
    认歌一律用不联网的假识别：shazam 是它的查表 {音频内容的 SHA256: { title, artist, … }}（见 server/recognizer.py 的 FakeShazam）。
    jianying：{ 文件名: 内容 } 时当成剪映的缓存文件夹。sfx：{ 相对路径: 秒数 } 时建一个音效库（本机设置 sfxLibrary），不给就是还没有音效库。
    返回 { url, stop() }；起不来时临时文件已经清掉。 */
export async function startServer(songs, { coverPool, shazam = {}, jianying, sfx } = {}) {
  const tmp = mkdtempSync(join(tmpdir(), 'hisound-page-'));
  try {
    const lib = join(tmp, 'lib');
    mkdirSync(lib);
    makeLibrary(lib, songs);
    const settings = {};
    if (coverPool) {
      settings.coverPool = join(tmp, 'pool');
      mkdirSync(settings.coverPool);
      coverPool.forEach((rgb, i) => writeFileSync(join(settings.coverPool, `${i}.png`), solidPng(rgb)));
    }
    if (jianying) {
      settings.jianyingMusic = join(tmp, 'jianying');
      mkdirSync(settings.jianyingMusic);
      Object.entries(jianying).forEach(([name, content]) => writeFileSync(join(settings.jianyingMusic, name), content));
    }
    if (sfx) {
      settings.sfxLibrary = join(tmp, 'sfx');
      Object.entries(sfx).forEach(([rel, seconds]) => {
        mkdirSync(dirname(join(settings.sfxLibrary, rel)), { recursive: true });
        writeFileSync(join(settings.sfxLibrary, rel), silentWav(seconds));
      });
    }
    mkdirSync(join(tmp, 'data'));
    writeFileSync(join(tmp, 'data', 'settings.json'), JSON.stringify(settings));
    writeFileSync(join(tmp, 'fake-shazam.json'), JSON.stringify(shazam));
    const { proc, url } = await launchServer(() => ['-I', join(ROOT, 'server', 'server.py')],
      { ...process.env, HISOUND_LIBRARY: lib, HISOUND_DATA: join(tmp, 'data'), HISOUND_FAKE_SHAZAM: join(tmp, 'fake-shazam.json') }, '/api/songs');
    return {
      url,
      async stop() {
        await stopProcess(proc);
        removeTemp(tmp);
      },
    };
  } catch (error) {
    removeTemp(tmp);
    throw error;
  }
}

/** 起一个问答台（scripts/ask），页都放在临时文件夹里：pages 是 { 页名: { 'page.json': 内容, 其他文件名: 内容 } }。
    返回 { url, home 临时文件夹, stop() }。问答台要从自己的文件夹里找模块，所以不加 -I。 */
export async function startAsk(pages) {
  const home = mkdtempSync(join(tmpdir(), 'hisound-ask-'));
  try {
    for (const [name, files] of Object.entries(pages)) {
      mkdirSync(join(home, name));
      for (const [file, body] of Object.entries(files)) writeFileSync(join(home, name, file), typeof body === 'string' ? body : JSON.stringify(body));
    }
    const { proc, url } = await launchServer((port) => [join(ROOT, 'scripts', 'ask', 'ask.py'), 'serve', '--port', String(port)],
      { ...process.env, ASK_HOME: home }, '/api/pages');
    return {
      url,
      home,
      async stop() {
        await stopProcess(proc);
        removeTemp(home);
      },
    };
  } catch (error) {
    removeTemp(home);
    throw error;
  }
}

/** 开一个无头 Chrome，返回一个页面：goto、run（在页面里算一个表达式）、waitFor、click、type、key、mouse、clickAt、screenshot、failRequests、close。
    errors 里攒着页面上没接住的脚本错误，测试结束时应该是空的。开不起来时 Chrome 已经关掉、临时资料夹已经清掉。 */
export async function openPage({ width = 1440, height = 900 } = {}) {
  const profile = mkdtempSync(join(tmpdir(), 'hisound-chrome-'));
  let chrome;
  try {
    chrome = spawnChrome(profile, width, height);
    return await connect(chrome, profile, width, height);
  } catch (error) {
    if (chrome) await stopProcess(chrome);
    removeTemp(profile);
    throw error;
  }
}

const spawnChrome = (profile, width, height) => spawn(chromePath, [
  '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check',
  '--mute-audio', '--autoplay-policy=no-user-gesture-required',   // 悬停试听要能放（真人用时浏览器要先点一下页面），但不出声
  '--disable-gpu', '--hide-scrollbars', '--force-color-profile=srgb', '--font-render-hinting=none', `--window-size=${width},${height}`, 'about:blank',
], { stdio: 'ignore' });

async function connect(chrome, profile, width, height) {
  let port;
  for (let i = 0; !port; i++) {                                 // 端口由 Chrome 自己挑，写在资料夹的 DevToolsActivePort 里
    try { port = readFileSync(join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0]; } catch { /* 还没写 */ }
    if (i > 100) throw new Error('Chrome 10 秒内没起来');
    if (!port) await sleep(100);
  }
  let target;
  for (let i = 0; !target; i++) {
    try { target = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === 'page'); } catch { /* 还没好 */ }
    if (i > 100) throw new Error('Chrome 的调试接口 10 秒内没好');
    if (!target) await sleep(100);
  }
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  let seq = 0;
  const waiting = new Map(), listeners = new Map(), errors = [];
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id && waiting.has(m.id)) {
      const { resolve, reject, method } = waiting.get(m.id);
      waiting.delete(m.id);
      return m.error ? reject(new Error(`${method}：${m.error.message}`)) : resolve(m.result);
    }
    (listeners.get(m.method) || []).forEach((fn) => fn(m.params));
  };
  const send = (method, params = {}) => patient(new Promise((resolve, reject) => {
    const id = ++seq;
    waiting.set(id, { resolve, reject, method });
    ws.send(JSON.stringify({ id, method, params }));
  }), `Chrome 的 ${method}`);
  const on = (method, fn) => listeners.set(method, [...(listeners.get(method) || []), fn]);
  /** 等下一次 method 事件，等到后不再听。 */
  const once = (method) => new Promise((resolve) => {
    const fn = (params) => {
      listeners.set(method, listeners.get(method).filter((f) => f !== fn));
      resolve(params);
    };
    on(method, fn);
  });
  on('Runtime.exceptionThrown', (p) => errors.push(p.exceptionDetails.exception?.description || p.exceptionDetails.text));
  await send('Runtime.enable');
  await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });

  const page = {
    errors,
    async run(expression) {
      const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
      if (r.exceptionDetails) throw new Error(`页面里出错：${r.exceptionDetails.exception?.description || r.exceptionDetails.text}`);
      return r.result.value;
    },
    async waitFor(expression, what = expression, ms = 5000) {
      const end = Date.now() + ms;
      while (!(await page.run(expression))) {
        if (Date.now() > end) throw new Error(`等了 ${ms / 1000} 秒没等到：${what}`);
        await sleep(50);
      }
    },
    async goto(url) {
      const loaded = once('Page.loadEventFired');
      await send('Page.navigate', { url });
      await patient(loaded, `打开 ${url}`);
    },
    reload: () => page.goto(page.url),
    /** 以后每次打开页面，先在页面里跑这段脚本（比页面自己的脚本都早）。Mac App 就是这样往页面里放东西的，测试用它假装在 App 里。 */
    beforeLoad: (source) => send('Page.addScriptToEvaluateOnNewDocument', { source }),
    click: (selector) => page.run(`document.querySelector(${JSON.stringify(selector)}).click()`),
    /** 往输入框里填字，和人打字一样触发 input 事件。 */
    type: (selector, text) => page.run(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); el.focus();
      el.value = ${JSON.stringify(text)}; el.dispatchEvent(new Event('input', { bubbles: true })); })()`),
    /** 按一个键，和人按键一样（keydown、keyup 都发）。只用来按单个键：带 ⌘ 的组合键 Mac 上的 Chrome 可能自己拦下，
        测页面对组合键的反应用 shortcut()。 */
    async key(key) {
      const { code, vk } = /^\d$/.test(key) ? { code: `Digit${key}`, vk: 48 + +key } : { Escape: { code: 'Escape', vk: 27 },
        ArrowLeft: { code: 'ArrowLeft', vk: 37 }, ArrowRight: { code: 'ArrowRight', vk: 39 }, '/': { code: 'Slash', vk: 191 },
        Enter: { code: 'Enter', vk: 13 }, Backspace: { code: 'Backspace', vk: 8 }, ' ': { code: 'Space', vk: 32 }, Tab: { code: 'Tab', vk: 9 } }[key];
      const base = { key, code, windowsVirtualKeyCode: vk };
      const text = key.length === 1 ? key : { Enter: '\r' }[key];
      await send('Input.dispatchKeyEvent', { type: 'keyDown', ...base, ...(text ? { text } : {}) });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', ...base });
    },
    /** 鼠标：type 是 mouseMoved、mousePressed、mouseReleased；button 是 left、right；和人用鼠标一样，悬停、右键菜单都会触发。 */
    mouse: (type, x, y, { button = 'none', clickCount = 0, modifiers = 0 } = {}) =>
      send('Input.dispatchMouseEvent', { type, x, y, button, clickCount, modifiers }),
    /** 在 (x, y) 点一下（左键或右键）。 */
    async clickAt(x, y, button = 'left', modifiers = 0) {
      await page.mouse('mouseMoved', x, y);
      await page.mouse('mousePressed', x, y, { button, clickCount: 1, modifiers });
      await page.mouse('mouseReleased', x, y, { button, clickCount: 1, modifiers });
    },
    /** 一个元素中心的坐标。 */
    center: (selector) => page.run(`(() => { const b = document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect();
      return { x: Math.round(b.x + b.width / 2), y: Math.round(b.y + b.height / 2) }; })()`),
    /** 在页面里发一个组合键（比如 ⌘F：shortcut('f', { metaKey: true })），只测页面自己的反应。 */
    shortcut: (key, mods) => page.run(`document.activeElement.dispatchEvent(new KeyboardEvent('keydown',
      { key: ${JSON.stringify(key)}, bubbles: true, cancelable: true, ...${JSON.stringify(mods)} }))`),
    /** 浏览器里开着的标签页的地址（点了开新窗口的链接后，查它开没开）。 */
    tabs: async () => (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).filter((t) => t.type === 'page').map((t) => t.url),
    /** 把这一页切回最前面：点链接开了新窗口以后，这一页到了后台，Chrome 会压着发给它的鼠标事件。 */
    front: () => send('Page.bringToFront'),
    /** 把窗口改成 width × height（看窄窗口下的样子）。 */
    resize: (width, height = 900) => send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false }),
    /** 假装系统设了（reduce 为 false：没设）「减少动态效果」。检查机的系统可能开着它，要看动画的测试先明确设成没设。 */
    reduceMotion: (reduce) => send('Emulation.setEmulatedMedia',
      { features: [{ name: 'prefers-reduced-motion', value: reduce ? 'reduce' : 'no-preference' }] }),
    async screenshot() {
      return Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64');
    },
    /** 让网址里含 part 的请求都像服务关了一样失败；on=false 恢复。 */
    async failRequests(part, on = true) {
      if (!on) return send('Fetch.disable');
      if (!page.failing) {
        page.failing = true;
        page.on('Fetch.requestPaused', (p) => send('Fetch.failRequest', { requestId: p.requestId, errorReason: 'ConnectionRefused' }));
      }
      return send('Fetch.enable', { patterns: [{ urlPattern: `*${part}*` }] });
    },
    on,
    async close() {
      ws.close();
      await stopProcess(chrome);
      removeTemp(profile);
    },
  };
  on('Page.frameNavigated', (p) => { if (!p.frame.parentId) page.url = p.frame.url; });
  return page;
}
