/* 长列表只画眼前的几排（工单-031）：几千个音效全画出来，页面里有二十多万个元素，点一下、搜一个字都要卡一两秒。
   列表还是同一个网格，只画眼前这几排、上下各多画几排；上面、下面没画的用等高的空白撑着，滚动条和滚到的位置都和全画出来一样。
   这里只算该画哪一段，不碰页面（list.js 照着画）。一排是网格里的一行：两栏时一排两首。 */

export const BUFFER_ROWS = 8;                              // 眼前上下各多画几排：滚得快也不露白
export const KEEP_ROWS = 2;                                // 已画的比眼前上下还多这么多排，就先不重画（滚一点点不动）

/** 眼前是第几排到第几排（不含 last）。view：{ count 一共几首, cols 几栏, rowH 一排多高, top 滚过了多高, viewH 看得见多高 }。
    滚过头（列表刚变短、还没跟上）时按滚到底算。 */
function inView({ count, cols, rowH, top, viewH }) {
  const rows = Math.ceil(count / cols);
  const y = Math.min(Math.max(0, top), Math.max(0, rows * rowH - viewH));
  return { rows, first: Math.floor(y / rowH), last: Math.min(rows, Math.ceil((y + viewH) / rowH)) };
}

/** 该画哪一段：{ start, end 第几首到第几首（不含 end）, before、after 上面、下面空白的高, cols, count }。 */
export function sliceFor(view) {
  const { rows, first, last } = inView(view);
  const a = Math.max(0, first - BUFFER_ROWS), b = Math.min(rows, last + BUFFER_ROWS);
  return { start: a * view.cols, end: Math.min(view.count, b * view.cols), before: a * view.rowH, after: (rows - b) * view.rowH,
    cols: view.cols, count: view.count };
}

/** 已画的这一段还够不够：栏数、首数没变，眼前这几排连同上下各 KEEP_ROWS 排都在里面。 */
export function covers(slice, view) {
  if (!slice || slice.cols !== view.cols || slice.count !== view.count) return false;
  const { rows, first, last } = inView(view);
  return slice.start <= Math.max(0, first - KEEP_ROWS) * view.cols && slice.end >= Math.min(view.count, Math.min(rows, last + KEEP_ROWS) * view.cols);
}
