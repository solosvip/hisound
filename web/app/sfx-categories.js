/* 音效页左边栏的分类（规格-06）：大类按分类表的先后列出；点一个大类看这一类全部，并在下面展开它的小类，别的大类收起；
   再点小类只看这个小类。「待整理」有音效时放在最下面。只看不改：分类就是音效库里的文件夹。
   每一项带 data-category（大类），小类再带 data-sub；点了怎么换视图由左边栏（sidebar.js）管。 */
import { esc } from './dom.js';
import { icon } from './icons.js';

const item = ({ cls, big, sub, label, count, active, glyph = '' }) => `<a class="nav-item${cls}${active ? ' is-active' : ''}" role="button" tabindex="0"`
  + ` data-category="${esc(big)}"${sub === undefined ? '' : ` data-sub="${esc(sub)}"`}${active ? ' aria-current="true"' : ''}>`
  + `${glyph}<span class="nav-item-label">${esc(label)}</span><span class="nav-item-count">${count}</span></a>`;

/** tree：categoryTree 算好的 [{ name, count, inbox, subs }]；view：音效页现在看的；ready：音效库读到了没有。回「分类」那一列的 HTML。 */
export function categoriesHtml(tree, view, ready) {
  if (!tree.length) return `<p class="app-sidebar-hint">${ready ? '音效库里的文件夹会列在这里' : ''}</p>`;
  const open = view.type === 'category' ? view.id : null;
  return tree.map((big) => {
    const isOpen = open === big.name, subs = isOpen ? big.subs : [];
    const head = item({ cls: `${big.inbox ? ' is-inbox' : ''}${isOpen && view.sub ? ' is-open' : ''}`, big: big.name, label: big.name,
      count: big.count, active: isOpen && !view.sub, glyph: icon(big.inbox ? 'inbox' : 'folder') });
    return head + (subs.length ? `<div class="nav-subitems" role="group" aria-label="${esc(big.name)}的小类">${subs.map((s) => item({
      cls: ' nav-subitem', big: big.name, sub: s.name, label: s.name, count: s.count, active: isOpen && view.sub === s.name })).join('')}</div>` : '');
  }).join('');
}

/** 点开的大类连同小类滚进看得见的地方（分类多、窗口矮时，点了靠下的大类，小类不藏在底下）。 */
export function revealOpen(el) {
  const group = el.querySelector('.nav-subitems');
  if (!group) return;
  group.lastElementChild.scrollIntoView({ block: 'nearest' });
  group.previousElementSibling.scrollIntoView({ block: 'nearest' });   // 小类多到放不下时，至少大类那一行看得见
}
