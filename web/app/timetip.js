/* 波形上的时间提示：鼠标在波形（或波形收起时的细进度线）上移动，上方出一个小黑块写着这个位置是几分几秒，
   波形上跟着一条细线。点下去就从这里开始放。 */
import { fractionAt } from './dom.js';
import { durationLabel } from './library.js';

/** durationOf(元素) → 这块波形对应那首的秒数（不知道就回 0，不出提示）；labelOf(元素) → 把秒数写成字的办法（音效到 0.1 秒）。 */
export function mountTimeTip(durationOf, labelOf = () => durationLabel) {
  document.body.insertAdjacentHTML('beforeend', '<div class="tooltip" aria-hidden="true"></div>');
  const tip = document.body.lastElementChild;
  const hide = () => tip.classList.remove('is-shown');
  document.addEventListener('mousemove', (e) => {
    const w = e.target.closest?.('.waveform:not(.is-pending):not(.is-failed), .list-item-progress');
    const dur = w ? durationOf(w) : 0;
    if (!dur) return hide();
    const f = fractionAt(w, e.clientX), r = w.getBoundingClientRect();
    tip.textContent = labelOf(w)(f * dur);
    tip.style.left = `${e.clientX}px`;
    tip.style.top = `${r.top}px`;
    tip.classList.add('is-shown');
    const line = w.querySelector('.waveform-hover');
    if (line) line.style.left = `${Math.round(f * r.width)}px`;
  }, { passive: true });
  ['scroll', 'dragstart', 'mousedown'].forEach((type) => document.addEventListener(type, hide, { capture: true, passive: true }));
}
