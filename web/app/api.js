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

/** 曲库：{ songs: [{ id, title, artist, album, date, dur, added, src, file 音频文件名, size, hasCover, coverKey 用的是哪张封面,
    moods: [情绪编号] }], hours, stars: {编号: 时间}, moods: [{ id, name, color }], coverPool 开没开封面池 } */
export const loadLibrary = () => getJson('/api/songs');
/** 音效库（规格-04）：{ folder 在哪, exists 在不在, effects: [{ id, name, category, dur, added, file, size }] }。 */
export const loadSfx = () => getJson('/api/sfx');
/** App 的设置框（规格-05）：{ library 现在用的曲库在哪, sfxLibrary 音效库在哪（家目录写成 ~） }。 */
export const loadSettings = () => getJson('/api/settings');
/** 换音效库（工单-029）：folder 是 App 选文件夹框给的完整路径。回 { folder }。 */
export const setSfxFolder = (folder) => postJson('/api/sfx/folder', { folder });
/** 在访达中显示音效库。 */
export const revealSfxFolder = () => postJson('/api/sfx/reveal-folder', {});

/** 一首的波形：120 个 0~100 的整数。 */
export const loadPeaks = (id) => getJson(`/api/peaks/${enc(id)}`);

/** 这首的缩略图。地址带上用的是哪张：换了封面，浏览器不会拿旧的。 */
export const thumbUrl = (song) => `/thumb/${enc(song.id)}${song.coverKey ? `?v=${song.coverKey}` : ''}`;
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

/** 换封面（工单-018）。「换一张」：从封面池挑一张给框里预览，回这张的编号；seen 是这次已经看过的编号。还没换，点保存才换。 */
export const shuffleCover = async (id, seen) => (await postJson('/api/cover/shuffle', { id, seen })).image;

/** 「选图片…」和拖图：把这张图原样传给服务存好，回编号。还没换，点保存才换。 */
export const uploadCover = async (file) => (await request('/api/cover/upload', {
  method: 'POST', headers: { 'Content-Type': file.type || 'application/octet-stream' }, body: file })).image;

/** 预览：还没保存的那张图。 */
export const coverImageUrl = (image) => `/cover-image/${enc(image)}`;

/** 点保存：这首换成这张，回 { song 换好后的这首 }。 */
export const setCover = (id, image) => postJson('/api/cover/set', { id, image });

/** 情绪的动作：create（name）、rename（mood, name）、remove（mood）、put / take（mood, ids）。
    回全部情绪和每首的归属 { moods, songs: {歌的编号: [情绪编号]} }，新建时还有 mood。 */
export const moodAction = (action, args) => postJson('/api/moods', { action, ...args });

/** 添加音乐（工单-019、020）。这一批待添加的：{ jobs: [{ id, name 原文件名, state, title, artist, album, hasCover, error, song }] }。
    state：waiting 等着认、identifying 在认、found 认出来了、unknown 没认出来、exists 曲库里已经有了、failed 出错、added 加进去了。 */
export const loadImport = async () => (await getJson('/api/import')).jobs;

/** 传一个拖进来、选好的文件（原样传），排进去认，回这一项。不是音频、太大时抛出原因。 */
export const uploadImport = async (file) => (await request(`/api/import/upload?name=${enc(file.name)}`, {
  method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file })).job;

/** 剪映缓存里曲库还没有的歌排进去认：回 { found 新排进去几首, jobs }。找不到剪映的缓存文件夹时抛出原因。 */
export const importFromJianying = () => postJson('/api/import/jianying', {});

/** 把勾上的加进曲库：items 是 [{ id, title, artist }]（歌名歌手只有没认出来的才用）。
    回 { added: [加进去的歌的编号], notes: {项的编号: 没加成的原因}, jobs }；一首都没加成时抛出原因。 */
export const addImported = (items) => postJson('/api/import/add', { items });

/** 清掉这一批里还没加进曲库的，回剩下的（正在认的那首留着）。 */
export const clearImport = async () => (await postJson('/api/import/clear', {})).jobs;

/** 试听待添加的那一首、看它的封面。 */
export const importAudioUrl = (id) => `/api/import/audio/${enc(id)}`;
export const importCoverUrl = (id) => `/api/import/cover/${enc(id)}`;
