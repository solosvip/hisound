/* 顶栏：标题和首数（排序、悬停试听、音量由后面的工单接上）。列表往下滚了，顶栏底下出一条细线。 */
import { $ } from './dom.js';

export function mountTopbar(el, scroller) {
  el.innerHTML = '<div class="page-title"><h1></h1><span class="page-title-count"></span></div><div class="spacer"></div>';
  scroller.forEach((s) => s.addEventListener('scroll', () => el.classList.toggle('is-lined', s.scrollTop > 0)));
  return {
    paint({ title, count = '', lined = false }) {
      $('h1', el).textContent = title;
      $('.page-title-count', el).textContent = count;
      el.classList.toggle('is-lined', lined);
    },
  };
}
