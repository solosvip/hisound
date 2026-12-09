/* 页面测试共用的几句「在页面里读东西、做动作」的表达式（交给 page.run 算），和假曲库的小工具。 */

/** 列表里画出来的每一首（不算加载中的骨架）。 */
export const shown = `[...document.querySelectorAll('#list .list-item:not(.is-skeleton)')]`;
export const titles = `${shown}.map((r) => r.querySelector('.list-item-title').textContent)`;
export const loaded = `${shown}.length > 0`;
/** 正在放的那一行的编号；没在放是 null。 */
export const playing = `document.querySelector('#list .list-item.is-playing')?.dataset.id ?? null`;

/** 第一个符合 selector 的元素的文字；没有是 null。 */
export const text = (selector) => `document.querySelector(${JSON.stringify(selector)})?.textContent ?? null`;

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
export const menuChecked = (label) => `[...document.querySelectorAll('.menu.is-context .menu-item')]
  .find((b) => b.textContent.trim() === ${JSON.stringify(label)})?.getAttribute('aria-checked') ?? null`;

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
