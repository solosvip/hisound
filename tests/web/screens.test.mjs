/* 截图比对（工单-001）：用假曲库打开新页面，按三种窗口宽度截图，和仓库里存的截图（tests/web/screens/）比。
   三种宽度正好是一首里放得下的三种样子：1440 波形、标签都在；1280 收起波形；1024 再收起标签，按钮悬停才浮出来。
   变了的像素超过 MAX_CHANGED 个就失败；新截图和差异图写进 tests/web/screens/out/，检查会把它作为附件上传。
   有意改了界面：从附件里拿新截图替换 tests/web/screens/ 里对应的那张，和改动放在同一个 PR 里。 */
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { after, before, describe, test } from 'node:test';
import { openPage, skipWithoutChrome, startServer } from './harness.mjs';
import { compare, decode, encode } from './png.mjs';
import { loaded, songId } from './selectors.mjs';

const skip = skipWithoutChrome();
const HERE = join(dirname(fileURLToPath(import.meta.url)), 'screens');
const OUT = join(HERE, 'out');
const MAX_CHANGED = 50;                                            // 改一个按钮的颜色就上百个像素；字体渲染的细微差别被容差吸收
const SHOTS = [1440, 1280, 1024].map((width) => ({ name: `music-${width}`, width, height: 900 }));
const SONGS = [['晚风吹过的站台', '林间小屋', 177], ['Neon Drift', 'Polar Youth', 119], ['夏日汽水', '橘子海岸', 117], ['雾中灯塔', '远山回声', 110],
  ['Paper Planes in July', 'Lumen & Oak', 244], ['城市的第一束光', '晨跑俱乐部', 196], ['Last Light Over Kyoto', 'Hana Sato', 202],
  ['追光者进行曲', '北纬三十度', 141], ['下雨天的猫', '软糖乐队', 235], ['Midnight Courier', 'The Velvet Line', 269], ['风吹麦浪', '', 187],
  ['Run Run Run', 'Kid Atlas', 242], ['星河入梦', '青柠', 168], ['咖啡馆的午后', '慢半拍', 288]]
  .map(([title, artist, dur], i) => ({ title, artist, dur, added: `2025-0${1 + (i % 9)}-${String(10 + i).padStart(2, '0')}T10:00:00` }));
const id = (title) => songId(SONGS, title);
/** 窗口里看得见、还没画出来的波形（收起的波形不会去拿，不等它们）。 */
const SHOWN_PENDING = `[...document.querySelectorAll('.waveform.is-pending')].some((w) => {
  const r = w.getBoundingClientRect();
  return r.width > 0 && r.bottom > 0 && r.top < innerHeight;
})`;

describe('截图比对：新页面在几种窗口宽度下没有意外走样', { skip }, () => {
  let server;
  before(async () => {
    server = await startServer(SONGS);
    const post = async (path, body) => {
      const res = await fetch(`${server.url}${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: server.url },
        body: JSON.stringify(body) });
      assert.ok(res.ok, `${path} ${res.status}`);
      return res.json();
    };
    const moods = {};
    for (const name of ['治愈', '热血', '悬疑']) moods[name] = (await post('/api/moods', { action: 'create', name })).mood.id;
    await post('/api/moods', { action: 'put', mood: moods['治愈'], ids: [id('晚风吹过的站台'), id('Neon Drift'), id('下雨天的猫')] });
    await post('/api/moods', { action: 'put', mood: moods['热血'], ids: [id('Neon Drift'), id('Run Run Run')] });
    await post('/api/moods', { action: 'put', mood: moods['悬疑'], ids: [id('雾中灯塔')] });
    await post('/api/star', { ids: [id('夏日汽水'), id('Midnight Courier')], on: true });
    mkdirSync(OUT, { recursive: true });
  });
  after(async () => {
    await server?.stop();
  });

  for (const shot of SHOTS) {
    test(`${shot.name}：${shot.width}×${shot.height}`, async () => {
      const page = await openPage({ width: shot.width, height: shot.height });
      try {
        await page.goto(`${server.url}/new`);
        await page.run(`localStorage.setItem('hisound.prefs', ${JSON.stringify(JSON.stringify({ compare: [id('雾中灯塔'), id('星河入梦')] }))})`);
        await page.reload();
        await page.waitFor(`${loaded} && document.fonts.status === 'loaded' && !${SHOWN_PENDING}`, '页面画完、看得见的波形和字体都到了');
        await new Promise((r) => setTimeout(r, 600));             // 等过场动画走完
        const actual = decode(await page.screenshot());
        writeFileSync(join(OUT, `${shot.name}.png`), encode(actual));
        const saved = join(HERE, `${shot.name}.png`);
        assert.ok(existsSync(saved), `还没有存的截图：从检查的附件里拿 out/${shot.name}.png 放到 tests/web/screens/${shot.name}.png`);
        const { changed, diff } = compare(decode(readFileSync(saved)), actual);
        if (diff) writeFileSync(join(OUT, `${shot.name}-diff.png`), encode(diff));
        assert.ok(changed <= MAX_CHANGED, `和存的截图比，有 ${changed} 个像素变了（最多容 ${MAX_CHANGED} 个）：看附件里的 out/${shot.name}-diff.png；`
          + `有意改的就用 out/${shot.name}.png 替换存的那张`);
        assert.deepEqual(page.errors, []);
      } finally {
        await page.close();
      }
    });
  }
});
