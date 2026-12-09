/* 和本机服务说话。出错一律变成一句给人看的话（ApiError），页面直接显示它。
   连不上服务（服务关了）和服务回了错是两回事：连不上时还会告诉 whenOffline 登记的人，好在页面上提示。 */
export class ApiError extends Error {}

export const OFFLINE = '连不上 hiSound 的服务，它可能已经关了。重新启动 hiSound 后点「重试」。';
const enc = encodeURIComponent;
const offlineListeners = [];

/** 登记：任何一次请求发现连不上服务时调 fn()。 */
export const whenOffline = (fn) => offlineListeners.push(fn);

async function request(url, init) {
  let res;
  try {
    res = await fetch(url, { cache: 'no-store', ...init });
  } catch {
    offlineListeners.forEach((fn) => fn());
    throw new ApiError(OFFLINE);
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(body?.error || `服务出错了（${res.status}），详情见服务日志。`);
  return body;
}

const getJson = (url) => request(url);
const postJson = (url, body) => request(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

/** 曲库：{ songs: [{ id, title, artist, album, date, dur, added, src, file 音频文件名, size, hasCover, moods: [情绪编号] }], hours,
    stars: {编号: 时间}, moods: [{ id, name, color }] } */
export const loadLibrary = () => getJson('/api/songs');

/** 一首的波形：120 个 0~100 的整数。 */
export const loadPeaks = (id) => getJson(`/api/peaks/${enc(id)}`);

export const thumbUrl = (id) => `/thumb/${enc(id)}`;
export const audioUrl = (id) => `/audio/${enc(id)}`;

/** 加上或去掉星标，回全部星标 {编号: 时间}。 */
export const setStars = async (ids, on) => (await postJson('/api/star', { ids, on })).stars;

/** 在访达里显示这几首（一起选中，好整批拖走）。 */
export const reveal = (ids) => postJson('/api/reveal', { ids });

/** 永久删除：回 { deleted: [删掉的编号], notes: {编号: 没删的原因或没删干净的说明} }；一首都没删成时抛出原因。 */
export const deleteSongs = (ids) => postJson('/api/delete', { ids });

/** 一首的详情里列表用不到的两样：{ edited 改过没有（能不能恢复）, how 识别依据的原文（没写就是空的） }。 */
export const loadDetails = (id) => getJson(`/api/details/${enc(id)}`);

/** 改歌名、歌手、专辑（写进曲库，服务改之前先备份）：回 { song 改好后的这首, edited }；歌名空着、写不进去时抛出原因。 */
export const saveDetails = (id, fields) => postJson('/api/details', { id, ...fields });

/** 恢复识别时的详情（hiSound 第一次改它之前的样子）：回 { song, edited }。 */
export const restoreDetails = (id) => postJson('/api/details/restore', { id });

/** 情绪的动作：create（name）、rename（mood, name）、remove（mood）、put / take（mood, ids）。
    回全部情绪和每首的归属 { moods, songs: {歌的编号: [情绪编号]} }，新建时还有 mood。 */
export const moodAction = (action, args) => postJson('/api/moods', { action, ...args });
