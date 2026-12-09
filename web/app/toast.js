/* 提示条：做完一件事说一句（放进了比较区、删掉了几首），出错时换成红色的感叹号、多停一会儿。 */
import { esc } from './dom.js';
import { icon } from './icons.js';

let el = null, timer = 0;

/** 提示条放在哪个元素里（整页排布里它浮在比较区上方）。 */
export function mountToast(parent) {
  parent.insertAdjacentHTML('beforeend', '<div class="toast" role="status" aria-live="polite"></div>');
  el = parent.lastElementChild;
}

/** 换个地方挂（音效页没有比较区，挂在页面底下那条空的上）。 */
export function moveToast(parent) {
  if (el && el.parentElement !== parent) parent.append(el);
}

export function toast(message, { error = false } = {}) {
  if (!el) return;
  el.classList.toggle('is-error', error);
  el.innerHTML = `${icon(error ? 'alert' : 'check')}<span>${esc(message)}</span>`;
  el.title = message;                                     // 太长被截断时，鼠标停上去看全
  el.classList.add('is-shown');
  clearTimeout(timer);
  timer = setTimeout(() => el.classList.remove('is-shown'), error ? 5000 : 2200);
}
