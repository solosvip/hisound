/* 从访达把音频文件拖进窗口（规格-03）：拖着文件进来，整个窗口盖一层「松手添加到曲库」（DESIGN.md 的 import-drop），
   松手把文件交给 onFiles(文件们)。从列表里拖歌（不是文件）不出这层；开着别的框时不管（详情框里拖图片是换封面）。
   enabled() 回 false 时（比如在看音效）拖文件进来什么都不做，也不让浏览器把页面换成这个文件。
   在 Mac App 里从列表拖歌，拖的是原文件（规格-05），拖回窗口也像拖文件：这时一律不管（isDraggingSongs），
   放到情绪、比较区上由它们自己接，放到别处就是没放。
   这层盖出来以后自己接住拖动（里面的字不接），所以从它上面离开就是拖出了窗口：不靠数进出了几层，
   也不靠 relatedTarget（Safari 内核里它常是空的，以后的 App 用的就是这个内核）。 */
import { hasFiles } from './dom.js';
import { isDraggingSongs } from './drag.js';
import { icon } from './icons.js';

const otherDialog = () => document.querySelector('.dialog-scrim .dialog:not(.import-dialog)');

export function mountImportDrop({ enabled, onFiles }) {
  document.body.insertAdjacentHTML('beforeend', `<div class="import-drop" aria-hidden="true"><div class="import-drop-target">
    <span class="import-drop-icon">${icon('upload')}</span><b>松手添加到曲库</b>
    <span class="import-drop-hint">先认出歌名歌手，你勾好再复制进曲库，原文件不动</span></div></div>`);
  const layer = document.body.lastElementChild;
  const outside = (e) => hasFiles(e) && !isDraggingSongs() && !otherDialog();   // 从窗口外拖进来的文件、没开着别的框
  const ours = (e) => outside(e) && enabled();
  const show = (on) => layer.classList.toggle('is-shown', on);

  window.addEventListener('dragenter', (e) => { if (ours(e)) show(true); });
  window.addEventListener('dragleave', (e) => { if (e.target === layer) show(false); });
  window.addEventListener('dragover', (e) => {
    if (!outside(e)) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = ours(e) ? 'copy' : 'none';
  });
  window.addEventListener('drop', (e) => {
    if (!outside(e)) return;
    e.preventDefault();
    show(false);
    if (enabled() && e.dataTransfer.files.length) onFiles([...e.dataTransfer.files]);
  });
}
