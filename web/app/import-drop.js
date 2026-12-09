/* 从访达把音频文件拖进窗口（规格-03）：拖着文件进来，整个窗口盖一层「松手添加到曲库」（DESIGN.md 的 import-drop），
   松手把文件交给 onFiles(文件们)。从列表里拖歌（不是文件）不出这层；开着别的框时不管（详情框里拖图片是换封面）。
   enabled() 回 false 时（比如在看音效）拖文件进来什么都不做，也不让浏览器把页面换成这个文件。 */
import { icon } from './icons.js';

const hasFiles = (e) => [...(e.dataTransfer?.types || [])].includes('Files');
const otherDialog = () => document.querySelector('.dialog-scrim .dialog:not(.import-dialog)');

export function mountImportDrop({ enabled, onFiles }) {
  document.body.insertAdjacentHTML('beforeend', `<div class="import-drop" aria-hidden="true"><div class="import-drop-target">${icon('drop')}
    <b>松手添加到曲库</b><span>先认出歌名歌手，你勾好再复制进曲库，原文件不动</span></div></div>`);
  const layer = document.body.lastElementChild;
  let depth = 0;                                           // 拖着经过一层层元素时进出成对，减到 0 才是离开了窗口
  const ours = (e) => hasFiles(e) && !otherDialog() && enabled();
  const show = (on) => layer.classList.toggle('is-shown', on);

  window.addEventListener('dragenter', (e) => {
    if (!ours(e)) return;
    depth += 1;
    show(true);
  });
  window.addEventListener('dragleave', (e) => {
    if (!ours(e)) return;
    depth = e.relatedTarget ? Math.max(0, depth - 1) : 0;    // 没有下一个元素：拖出了窗口
    if (!depth) show(false);
  });
  window.addEventListener('dragover', (e) => {
    if (!hasFiles(e) || otherDialog()) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = ours(e) ? 'copy' : 'none';
  });
  window.addEventListener('drop', (e) => {
    if (!hasFiles(e) || otherDialog()) return;
    e.preventDefault();
    depth = 0;
    show(false);
    if (enabled() && e.dataTransfer.files.length) onFiles([...e.dataTransfer.files]);
  });
}
