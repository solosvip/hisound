/* 列表重排的动画（工单-015，维护者选的「翻牌」）：加、取消星标后，眼前每个换了歌的格子各自滚一格——旧的滚出去、新的滚进来，
   都关在自己那一格里，不穿过别的格子。从改了星标的那首离开的那一格开始，一格一格滚到它落下的那一格；它落下后底色亮一下。
   用法：换行之前 const play = measure(list)，换完 play(changed, forward) 开始滚，返回滚完要多久（毫秒）。
   行要一直是列表的直接子元素、带 data-id；列表要是定位元素（旧的样子按格子的位置摆在列表里）。
   列表只画眼前几排（工单-031）：原来、现在各是哪首按格子的位置对，不按第几个对；往前还是往后滚由列表按整个列表算好了给。 */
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

/** 换行之前量一下：每一格原来是哪首、在眼前的格子留一份样子。返回 play(changed, forward)：
    changed 改了星标的那几首；forward 它们往前挪了（或者新冒出来）——各首往后让，新的从上面滚进来、从后往前滚；不然反过来。 */
export function measure(list) {
  list.getAnimations({ subtree: true }).forEach((a) => a.id === ROLL && a.finish());
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const before = rowsOf(list).map((row) => {
    const box = boxOf(row);
    return { id: row.dataset.id, box, copy: !reduced && near(list, box) ? row.cloneNode(true) : null };
  });
  return (changed = [], forward = true) => {
    const rows = rowsOf(list), heroes = new Set(changed);
    if (reduced) {
      rows.forEach((row) => heroes.has(row.dataset.id) && land(row));
      return 0;
    }
    const cells = new Map();                                // 格子（按位置）→ { box, id 原来是哪首, old 它的样子, row 现在这一行 }
    const cell = (box) => {
      const key = `${box.top} ${box.left}`;
      if (!cells.has(key)) cells.set(key, { box });
      return cells.get(key);
    };
    before.forEach((b) => Object.assign(cell(b.box), { id: b.id, old: b.copy }));
    rows.forEach((row) => { cell(boxOf(row)).row = row; });
    const slots = [...cells.values()].filter((c) => c.id !== c.row?.dataset.id && near(list, c.box))
      .sort((a, b) => (a.box.top - b.box.top || a.box.left - b.box.left) * (forward ? -1 : 1));
    const { duration, easing } = timing('--motion-reorder');
    const step = Math.min(timing('--motion-reorder-step').duration, timing('--motion-reorder-wave').duration / Math.max(1, slots.length - 1));
    const dir = forward ? 1 : -1;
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
    rows.forEach((row) => heroes.has(row.dataset.id) && !slots.some((s) => s.row === row) && land(row));
    return slots.length ? (slots.length - 1) * step + duration : 0;
  };
}
