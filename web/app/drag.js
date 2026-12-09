/* 拖歌：从列表拖一首或选中的几首，放到左边的某个情绪上（归类）或底部的比较区里（比较）；拖到页面外放下一份音频文件。
   拖动时只有鼠标停着的那个地方变色；松手一律清掉（放下后列表会重画、被拖的那行被换掉，它的 dragend 传不过来，所以放下时也清）。
   在 Mac App 里拖出窗口的是曲库里的原文件，选中几首就是几个（App 接手，规格-05）；拖回窗口里，App 那边看到的是文件，
   所以「从访达拖文件进来添加」要问 isDraggingSongs() 分清是不是自己拖出去的歌。 */
import { esc } from './dom.js';
import { inApp, tellApp } from './native.js';

let ids = [];                                              // 正在拖的歌
let marked = null;                                         // { el, cls }：现在亮着的那个落点
let songDrag = false;                                      // 从列表拖歌的这一次还没完（ids 放下就清，这个等放下的事都处理完才清）

document.body.insertAdjacentHTML('beforeend', '<div class="drag-ghost is-offscreen" aria-hidden="true"></div>');
const ghost = document.body.lastElementChild;              // 浏览器拿它拍一张图跟着鼠标走，本身不露面

function mark(el, cls) {
  if (marked?.el === el) return;
  marked?.el.classList.remove(marked.cls);
  marked = el ? { el, cls } : null;
  el?.classList.add(cls);
}

function endDrag() {
  mark(null);
  ids = [];
}
document.addEventListener('dragend', () => {
  endDrag();
  songDrag = false;
});
// 放下：等这一下所有接的人（包括 window 上的）都处理完再清；被拖的那行被换掉时 dragend 传不过来，鼠标松开后一动也清
window.addEventListener('drop', () => setTimeout(() => { songDrag = false; }), true);
document.addEventListener('mousemove', (e) => { if (!e.buttons) songDrag = false; });

/** 现在是不是正在从列表拖歌（拖回窗口时页面看到的可能是文件）。 */
export const isDraggingSongs = () => songDrag;

/** 开始拖：songIds 要拖的歌，cover 第一首封面的地址（没有就空），label 跟着鼠标的那块上写什么；
    file { name, url } 是拖到页面外（剪映、访达、桌面）时放下的文件：Chrome 按这个地址下载一份副本，取这个名字。
    浏览器一次只能拖出一个文件，所以选中几首拖时，拖到页面外的只有按住的那一首。
    在 Mac App 里不用 file：告诉 App 拖的是哪几首，App 把它们的原文件一起拖出去。 */
export function startDrag(e, songIds, cover, label, file) {
  ids = songIds;
  songDrag = true;
  ghost.innerHTML = `${cover ? `<img src="${esc(cover)}" alt="">` : ''}${esc(label)}`;
  e.dataTransfer.setData('text/plain', label);
  if (inApp) {
    tellApp({ type: 'drag', ids: songIds });
  } else if (file) {                                       // 冒号是这串数据的分隔符，文件名里的冒号换掉
    const name = file.name.replaceAll(':', '-');
    e.dataTransfer.setData('DownloadURL', `application/octet-stream:${name}:${new URL(file.url, location.href)}`);
  }
  e.dataTransfer.effectAllowed = 'copy';
  e.dataTransfer.setDragImage(ghost, 20, 20);
}

/** 一块区域接住拖来的歌：find(事件的目标) 找出落点元素（不是落点回 null），cls 是落点亮起时加的类，onDrop(落点, 歌) 放下时调。 */
export function acceptDrops(root, { find, cls, onDrop }) {
  root.addEventListener('dragover', (e) => {
    if (!ids.length) return;
    const target = find(e.target);
    mark(target, cls);
    if (target) {
      e.preventDefault();
      e.dataTransfer.dropEffect = 'copy';
    }
  });
  root.addEventListener('dragleave', (e) => { if (marked && !root.contains(e.relatedTarget)) mark(null); });
  root.addEventListener('drop', (e) => {
    const target = find(e.target), got = ids;
    if (!target || !got.length) return;
    e.preventDefault();
    endDrag();
    onDrop(target, got);
  });
}
