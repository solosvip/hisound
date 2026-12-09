/* 和本机服务说话。出错一律变成一句给人看的话（ApiError），页面直接显示它。 */
export class ApiError extends Error {}

const enc = encodeURIComponent;

async function getJson(url) {
  let res;
  try {
    res = await fetch(url, { cache: 'no-store' });
  } catch {
    throw new ApiError('连不上 hiSound 的服务，它可能已经关了。重新启动 hiSound 后点「重试」。');
  }
  if (!res.ok) throw new ApiError(`服务出错了（${res.status}），详情见服务日志。`);
  return res.json();
}

/** 曲库：{ songs: [{ id, title, artist, dur, added, hasCover, … }], hours, bytes, stars } */
export const loadLibrary = () => getJson('/api/songs');

/** 一首的波形：120 个 0~100 的整数。 */
export const loadPeaks = (id) => getJson(`/api/peaks/${enc(id)}`);

export const thumbUrl = (id) => `/thumb/${enc(id)}`;
