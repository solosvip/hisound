/* 列表重排的动画（工单-015）：加、取消星标后，眼前的各首从原来的位置滑到新位置，不是一下子跳过去。
   改了星标的那几首浮起来挪过去（和正在放的那首一样的浮起），落下后影子退掉；别的歌挪动时铺上底色，叠过去时字不打架。
   原来不在眼前、挪进眼前的，在新位置淡入。系统设了「减少动态效果」就不动。
   用法：重排前 const play = measure(列表)，把行挪好（只挪、不重画），再 play(改了的歌) → 动画要多久（毫秒）。 */
import { $$ } from './dom.js';

/** 动效令牌（DESIGN.md「Motion」）→ element.animate 要的时长（毫秒）和缓动。 */
function motion(name) {
  const [time, ...curve] = getComputedStyle(document.documentElement).getPropertyValue(name).trim().split(' ');
  return { duration: parseFloat(time) * (time.endsWith('ms') ? 1 : 1000), easing: curve.join(' ') };
}

/** 眼前（上下各多算一行）的各首：编号 → { 行, 位置 }。位置算上正在走的动画，连点几下时从半路接着挪。 */
function onScreen(list) {
  const box = list.getBoundingClientRect(), out = new Map();
  for (const row of $$(':scope > .list-item[data-id]', list)) {
    const r = row.getBoundingClientRect();
    if (r.bottom > box.top - r.height && r.top < box.bottom + r.height) out.set(row.dataset.id, { row, r });
  }
  return out;
}

/** 动画走完（又有新的接上就等新的）再摘掉挪动时的样子。 */
function settle(row) {
  if (!row.getAnimations().length) row.classList.remove('is-moving', 'is-lifted');
}

/** 重排前调：记下眼前各首在哪。返回 play(改了的歌的编号)：重排后调，各首从原位置挪过去，返回动画要多久（毫秒）。 */
export function measure(list) {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return () => 0;
  const before = onScreen(list);
  return (changed = []) => {
    const { duration, easing } = motion('--motion-reorder'), lifted = new Set(changed);
    for (const [id, { row, r }] of onScreen(list)) {
      const was = before.get(id)?.r;
      if (!was) {
        row.animate([{ opacity: 0 }, { opacity: 1 }], { duration, easing });
        continue;
      }
      const dx = was.left - r.left, dy = was.top - r.top;
      if (!dx && !dy) continue;
      row.classList.add(lifted.has(id) ? 'is-lifted' : 'is-moving');
      const move = row.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: 'none' }], { duration, easing });
      move.finished.then(() => settle(row), () => settle(row));
    }
    return duration;
  };
}
