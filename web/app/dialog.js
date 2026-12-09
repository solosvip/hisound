/* 框：整页盖一层遮罩，中间一张卡片浮上来（DESIGN.md 的 dialog 零件）。两种：
   confirmDialog 找不回来的动作（永久删除歌、删掉一个情绪）先问一句；openDialog 给详情框这类要填东西的框用。
   框开着时别的快捷键（数字键、空格、⌫）都不算；Tab 只在框里转；Esc、点遮罩都等于取消。 */
import { $$, esc, token } from './dom.js';

let closeOpen = null;
const FOCUSABLE = 'button:not([disabled]):not([hidden]), input:not([disabled]):not([hidden]), [tabindex="0"]';   // 藏起来的选文件框不算，不然 Tab 转不回第一个

/** 打开一个框。html 是卡片里面的内容，cls 给卡片加的类名，role、labelledby、describedby 照无障碍写法填。
    回 { card, scrim, close }：scrim 是框后面那层遮罩；close(answer) 关上框，再调 onClose(answer)；按 Esc、点遮罩等于 close(false)，holds() 回 true 时（比如正在保存）不关。
    打开时焦点在卡片上（不在任何按钮上）；第一次按 Tab 到框里第一个能点的东西。onKey(e) 先看每一次按键，回 true 表示它处理了。 */
export function openDialog({ html, cls = '', role = 'dialog', labelledby, describedby, onClose, onKey, holds = () => false }) {
  closeOpen?.(false);
  const restore = document.activeElement;
  const aria = `aria-modal="true"${labelledby ? ` aria-labelledby="${labelledby}"` : ''}${describedby ? ` aria-describedby="${describedby}"` : ''}`;
  document.body.insertAdjacentHTML('beforeend', `<div class="dialog-scrim">
    <div class="dialog${cls ? ` ${cls}` : ''}" role="${role}" tabindex="-1" ${aria}>${html}</div></div>`);
  const scrim = document.body.lastElementChild, card = scrim.firstElementChild;
  const margin = token('--spacing-xl');
  const place = () => {                                    // 居中，但落在整像素上：卡片或窗口的高是奇数时，居中会差半个像素，字发虚
    const top = Math.max(margin, Math.round((scrim.clientHeight - card.offsetHeight) / 2));
    const left = Math.max(margin, Math.round((scrim.clientWidth - card.offsetWidth) / 2));
    card.style.margin = `${top}px 0 0 ${left}px`;
  };
  const watch = new ResizeObserver(place);                 // 框里多出一行出错条、窗口变大小，都重新放
  watch.observe(card);
  watch.observe(scrim);
  place();
  requestAnimationFrame(() => scrim.classList.add('is-open'));
  card.focus();
  const close = (answer) => {
    if (closeOpen !== close) return;
    closeOpen = null;
    watch.disconnect();
    document.removeEventListener('keydown', keydown, true);
    scrim.remove();
    restore?.focus?.({ preventScroll: true });
    onClose?.(answer);
  };
  function keydown(e) {
    e.stopPropagation();
    if (onKey?.(e)) return;
    if (e.key === 'Escape' && !holds()) close(false);
    if (e.key === 'Tab') {
      e.preventDefault();
      const all = $$(FOCUSABLE, card), at = all.indexOf(document.activeElement);
      const next = at < 0 ? (e.shiftKey ? all.length - 1 : 0) : (at + (e.shiftKey ? -1 : 1) + all.length) % all.length;
      all[next]?.focus();
    }
  }
  closeOpen = close;
  document.addEventListener('keydown', keydown, true);
  scrim.addEventListener('mousedown', (e) => { if (e.target === scrim && !holds()) close(false); });
  return { card, scrim, close };
}

/** 确认框：宋体标题说清要做什么，下面一句后果，右下「取消」和红色的确认。按回车不会误删（焦点不在按钮上）。
    回 Promise：确认 true，取消 false。 */
export function confirmDialog({ title, detail, confirm }) {
  return new Promise((resolve) => {
    const { card, close } = openDialog({
      role: 'alertdialog', labelledby: 'dialog-title', describedby: 'dialog-detail', onClose: resolve,
      html: `<div class="dialog-title" id="dialog-title">${esc(title)}</div><div class="dialog-detail" id="dialog-detail">${esc(detail)}</div>
        <div class="dialog-actions"><button class="button-tool" data-answer="no">取消</button>
          <button class="button-danger" data-answer="yes">${esc(confirm)}</button></div>`,
    });
    card.addEventListener('click', (e) => {
      const b = e.target.closest('[data-answer]');
      if (b) close(b.dataset.answer === 'yes');
    });
  });
}
