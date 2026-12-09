/* 列表重排的动画（工单-015，维护者选的「翻牌」）：加、取消星标后，眼前每个换了歌的格子各自滚一格——旧的滚出去、新的滚进来，
   都关在自己那一格里，不穿过别的格子。从改了星标的那首离开的那一格开始，一格一格滚到它落下的那一格；它落下后底色亮一下。
   用法：换行之前 const play = measure(list)，换完 play(changed) 开始滚，返回滚完要多久（毫秒）。
   行要一直是列表的直接子元素、带 data-id；列表要是定位元素（旧的样子按格子的位置摆在列表里）。 */
import { $$ } from './dom.js';

const ROLL = 'reorder';                                    // 本模块起的动画都叫这个名字，下次重排前先让它们滚完

function timing(name) {
  const [time, ...curve] = getComputedStyle(document.documentElement).getPropertyValue(name).trim().split(' ');
  return { duration: parseFloat(time) * (time.endsWith('ms') ? 1 : 1000), easing: curve.join(' ') || 'linear' };
}

const rowsOf = (list) => $$(':scope > .list-item[data-id]', list);
const boxOf = (row) => ({ left: row.offsetLeft, top: row.offsetTop, width: row.offsetWidth, height: row.offsetHeight });

/** 这一格在不在眼前（上下各多算一格）。 */
function near(list, box) {
  return box.top + box.height * 2 > list.scrollTop && box.top - box.height < list.scrollTop + list.clientHeight;
}

/** 旧的样子：原来那一行的一份拷贝，摆在它原来的格子上，只给眼睛看（点不到、读屏不读、不算列表里的歌）。 */
function ghost(list, copy, box) {
  copy.classList.remove('is-hover', 'is-landing');
  copy.classList.add('is-ghost');
  [copy, ...copy.querySelectorAll('[data-id]')].forEach((el) => el.removeAttribute('data-id'));
  copy.querySelectorAll('[data-act]').forEach((el) => el.removeAttribute('data-act'));
  copy.setAttribute('aria-hidden', 'true');
  copy.inert = true;
  Object.assign(copy.style, { left: `${box.left}px`, top: `${box.top}px`, width: `${box.width}px`, height: `${box.height}px` });
  list.append(copy);
  return copy;
}

function landed(e) {
  if (e.target !== this) return;                            // 行里别的东西（比如星星）动完也会冒上来，不算
  this.classList.remove('is-landing');
  this.removeEventListener('animationend', landed);
}

function land(row) {
  row.classList.remove('is-landing');
  void row.offsetWidth;                                     // 连着点两次也从头亮
  row.classList.add('is-landing');
  row.addEventListener('animationend', landed);
}

/** 换行之前量一下：每一格原来是哪首、在眼前的格子留一份样子。返回 play(changed)。 */
export function measure(list) {
  list.getAnimations({ subtree: true }).forEach((a) => a.id === ROLL && a.finish());
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const before = rowsOf(list).map((row) => {
    const box = boxOf(row);
    return { id: row.dataset.id, box, copy: !reduced && near(list, box) ? row.cloneNode(true) : null };
  });
  return (changed = []) => {
    const rows = rowsOf(list), at = new Map(rows.map((r, i) => [r.dataset.id, i]));
    const was = new Map(before.map((b, i) => [b.id, i]));
    if (reduced) {
      changed.forEach((id) => at.has(id) && land(rows[at.get(id)]));
      return 0;
    }
    // 改了星标的那首往前挪了（或者新冒出来）：各首往后让，新的从上面滚进来、从后往前滚；往后挪（或者没了）就反过来
    const forward = changed.some((id) => at.has(id) && (!was.has(id) || at.get(id) < was.get(id)));
    const slots = [];
    for (let k = 0; k < Math.max(before.length, rows.length); k++) {
      if (before[k]?.id === rows[k]?.dataset.id) continue;
      const box = before[k]?.box ?? boxOf(rows[k]);
      if (!near(list, box)) continue;
      slots.push({ k, box, old: before[k]?.copy, row: rows[k] });
    }
    slots.sort((a, b) => (forward ? b.k - a.k : a.k - b.k));
    const { duration, easing } = timing('--motion-reorder');
    const step = Math.min(timing('--motion-reorder-step').duration, timing('--motion-reorder-wave').duration / Math.max(1, slots.length - 1));
    const dir = forward ? 1 : -1, heroes = new Set(changed);
    slots.forEach(({ box, old, row }, i) => {
      const h = box.height, delay = i * step;
      const shut = dir > 0 ? `inset(0 0 ${h}px 0)` : `inset(${h}px 0 0 0)`, open = dir > 0 ? `inset(${h}px 0 0 0)` : `inset(0 0 ${h}px 0)`;
      if (old) {
        const out = ghost(list, old, box).animate([{ translate: '0 0', clipPath: 'inset(0)' }, { translate: `0 ${dir * h}px`, clipPath: shut }],
          { id: ROLL, duration, delay, easing, fill: 'both' });
        out.finished.then(() => out.effect.target.remove(), () => out.effect.target.remove());
      }
      if (!row) return;
      const roll = row.animate([{ translate: `0 ${-dir * h}px`, clipPath: open }, { translate: '0 0', clipPath: 'inset(0)' }],
        { id: ROLL, duration, delay, easing, fill: 'backwards' });
      if (heroes.has(row.dataset.id)) roll.finished.then(() => land(row), () => 0);
    });
    changed.forEach((id) => at.has(id) && !slots.some((s) => s.row?.dataset.id === id) && land(rows[at.get(id)]));
    return slots.length ? (slots.length - 1) * step + duration : 0;
  };
}
