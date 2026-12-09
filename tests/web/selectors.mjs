/* 页面测试共用的几句「在页面里读东西、做动作」的表达式（交给 page.run 算），和假曲库的小工具。 */

/** 列表里画出来的每一首（不算加载中的骨架）。 */
export const shown = `[...document.querySelectorAll('#list .list-item:not(.is-skeleton, .is-ghost)')]`;   // 重排时滚出去的旧样子不算
export const titles = `${shown}.map((r) => r.querySelector('.list-item-title').textContent)`;
export const loaded = `${shown}.length > 0`;
/* 下面读东西的表达式都整个包在括号里：常拿来接 === 比较，不包的话 ?? 比 === 后算，「等它变成某个值」会一有东西就当成等到了。 */

/** 正在放的那一行的编号；没在放是 null。 */
export const playing = `(document.querySelector('#list .list-item.is-playing')?.dataset.id ?? null)`;

/** 第一个符合 selector 的元素的文字；没有是 null。 */
export const text = (selector) => `(document.querySelector(${JSON.stringify(selector)})?.textContent ?? null)`;

/** 假曲库里这首的编号：测试底座把第 i 首放在文件夹「00i 歌名」里，编号就是文件夹名。 */
export const songId = (songs, title) => `${String(songs.findIndex((s) => s.title === title) + 1).padStart(3, '0')} ${title}`;

/** 列表里这首那一行。 */
export const rowOf = (id) => `#list .list-item[data-id="${id}"]`;

/** n 天前（本地时间），写成歌曲详情里「识别时间」的样子。 */
export function daysAgo(n) {
  const d = new Date(Date.now() - n * 86400000);
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 19);
}

/** 在开着的右键菜单里点 label 那一项。 */
export const menuPick = (label) => `[...document.querySelectorAll('.menu.is-context .menu-item')]
  .find((b) => b.textContent.trim() === ${JSON.stringify(label)}).click()`;

/** 右键菜单里 label 那一项打没打勾：'true'、'false'，或没有这一项时 null。 */
export const menuChecked = (label) => `([...document.querySelectorAll('.menu.is-context .menu-item')]
  .find((b) => b.textContent.trim() === ${JSON.stringify(label)})?.getAttribute('aria-checked') ?? null)`;

/** 把 from 拖到 to 上放下：发浏览器拖放时会发的那几个事件。 */
export const dragTo = (from, to) => `(() => {
  const dt = new DataTransfer(), a = document.querySelector(${JSON.stringify(from)}), b = document.querySelector(${JSON.stringify(to)});
  const fire = (el, type) => el.dispatchEvent(new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer: dt }));
  fire(a, 'dragstart');
  fire(b, 'dragenter');
  fire(b, 'dragover');
  fire(b, 'drop');
  fire(a, 'dragend');
})()`;

/** 从 from 开始拖、不放下就松开：读出这次拖动带着的 type 数据（比如拖到页面外用的 DownloadURL）。 */
export const dragData = (from, type) => `(() => {
  const dt = new DataTransfer(), a = document.querySelector(${JSON.stringify(from)});
  a.dispatchEvent(new DragEvent('dragstart', { bubbles: true, cancelable: true, dataTransfer: dt }));
  const got = dt.getData(${JSON.stringify(type)});
  a.dispatchEvent(new DragEvent('dragend', { bubbles: true, dataTransfer: dt }));
  return got;
})()`;

/** 记下试听的经过（交给 page.run）：播放器每次开始放、放到头、出错，列表里每一行变成在放或不在放、时长那里显示什么，都带上时间记进 window.__trail。
    测试失败时把 trail 读出来写进说明，在检查机上也看得到当时发生了什么。 */
export const TRACE_PLAYBACK = `(() => {
  window.__trail = [];
  const note = (what) => __trail.push(Math.round(performance.now()) + ' ' + what);
  const play = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function () {
    if (!this.__traced) {
      this.__traced = true;
      ['playing', 'ended', 'error', 'emptied'].forEach((type) => this.addEventListener(type, () => note(type + ' t=' + this.currentTime.toFixed(2))));
    }
    note('play ' + decodeURIComponent(this.src.split('/').pop()) + ' from ' + this.currentTime.toFixed(2));
    return play.call(this);
  };
  new MutationObserver((changes) => changes.forEach((c) => {
    const row = c.target.closest?.('.list-item') || c.target.parentElement?.closest('.list-item');
    if (row) note(row.dataset.id + ' ' + row.querySelector('.list-item-duration').textContent + (row.classList.contains('is-playing') ? ' 在放' : ''));
  })).observe(document.querySelector('#list'), { subtree: true, childList: true, attributes: true, attributeFilter: ['class'] });
})()`;
export const trail = `window.__trail.slice(-40).join('\\n')`;

/** 在页面上的 selector 那里点右键（和人用鼠标一样，会弹出右键菜单）。 */
export async function rightClick(page, selector) {
  const { x, y } = await page.center(selector);
  await page.clickAt(x, y, 'right');
}

/** 把鼠标移到 selector 那里停着（悬停）。 */
export async function hover(page, selector) {
  const { x, y } = await page.center(selector);
  await page.mouse('mouseMoved', x, y);
}
