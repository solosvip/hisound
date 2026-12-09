/* 确认框：找不回来的动作（永久删除歌、删掉一个情绪）先问一句。DESIGN.md 的 dialog 零件。
   打开时焦点在框上、不在任何按钮上，按回车不会误删；Tab 先到「取消」；Esc、点遮罩都等于取消。返回 Promise：确认 true，取消 false。 */
import { $, esc } from './dom.js';

let pending = null;

export function confirmDialog({ title, detail, confirm }) {
  pending?.(false);
  const restore = document.activeElement;
  document.body.insertAdjacentHTML('beforeend', `<div class="dialog-scrim">
    <div class="dialog" role="alertdialog" tabindex="-1" aria-modal="true" aria-labelledby="dialog-title" aria-describedby="dialog-detail">
      <div class="dialog-title" id="dialog-title">${esc(title)}</div><div class="dialog-detail" id="dialog-detail">${esc(detail)}</div>
      <div class="dialog-actions"><button class="button-tool" data-answer="no">取消</button>
        <button class="button-danger" data-answer="yes">${esc(confirm)}</button></div></div></div>`);
  const scrim = document.body.lastElementChild, cancel = $('[data-answer="no"]', scrim), ok = $('[data-answer="yes"]', scrim);
  requestAnimationFrame(() => scrim.classList.add('is-open'));
  $('.dialog', scrim).focus();
  return new Promise((resolve) => {
    const done = (answer) => {
      pending = null;
      document.removeEventListener('keydown', onKey, true);
      scrim.remove();
      restore?.focus?.({ preventScroll: true });
      resolve(answer);
    };
    function onKey(e) {
      e.stopPropagation();                                 // 框开着时，别的快捷键（数字键、空格、⌫）都不算
      if (e.key === 'Escape') done(false);
      if (e.key === 'Tab') {                               // Tab 只在两个按钮之间来回
        e.preventDefault();
        (document.activeElement === cancel ? ok : cancel).focus();
      }
    }
    pending = done;
    document.addEventListener('keydown', onKey, true);
    scrim.addEventListener('mousedown', (e) => { if (e.target === scrim) done(false); });
    scrim.addEventListener('click', (e) => {
      const b = e.target.closest('[data-answer]');
      if (b) done(b.dataset.answer === 'yes');
    });
  });
}
