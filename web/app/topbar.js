/* 顶栏：标题和首数（排序、悬停试听、音量由后面的工单接上）。
   下面正在显示的那一块往下滚了，顶栏底下出一条细线。 */
import { $ } from './dom.js';

/** scrollers：顶栏下面可能显示的几块（同一时间只显示一块）。返回 paint({ title, count })。 */
export function mountTopbar(el, scrollers) {
  el.innerHTML = '<div class="page-title"><h1></h1><span class="page-title-count"></span></div><div class="spacer"></div>';
  const updateLine = () => el.classList.toggle('is-lined', scrollers.some((s) => !s.hidden && s.scrollTop > 0));
  scrollers.forEach((s) => s.addEventListener('scroll', updateLine, { passive: true }));
  return {
    paint({ title, count = '' }) {
      $('h1', el).textContent = title;
      $('.page-title-count', el).textContent = count;
      updateLine();
    },
  };
}
