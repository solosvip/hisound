/* 播放：一个 <audio> 管全部试听（悬停从头放、点哪跳哪、比较区接着同一位置放）。
   谁关心播放的样子就 onChange 登记，播放时每一帧都会收到 { id, t, dur, playing }。 */
import { audioUrl } from './api.js';

const audio = new Audio();
audio.preload = 'auto';
let current = null;                                        // 正在放（或暂停在）哪首的编号
let frame = 0;
const changeListeners = new Set(), errorListeners = new Set();

export const state = () => ({ id: current, t: audio.currentTime || 0, dur: audio.duration || 0, playing: !!current && !audio.paused });
const emit = () => changeListeners.forEach((fn) => fn(state()));

function tick() {
  emit();
  frame = !audio.paused && current ? requestAnimationFrame(tick) : 0;
}

/** 登记：播放的样子变了（换歌、进度走、停）时调 fn(state)。 */
export const onChange = (fn) => changeListeners.add(fn);
/** 登记：放不了时调 fn(一句给人看的话)。 */
export const onError = (fn) => errorListeners.add(fn);

/** 从第 t 秒开始放这首（已经在放这首就跳到 t）。 */
export function play(id, t = 0) {
  if (current !== id) {
    current = id;
    audio.src = audioUrl(id);
  }
  audio.currentTime = Math.max(0, t);
  audio.play().catch((err) => {
    if (err.name === 'AbortError' || current !== id) return;           // 放之前又换了歌，不算出错
    const why = err.name === 'NotAllowedError' ? '先在页面上点一下，浏览器才允许出声（浏览器的规定，点过一次就好）' : `这首放不了：${err.message}`;
    stop();
    errorListeners.forEach((fn) => fn(why));
  });
  if (!frame) frame = requestAnimationFrame(tick);
  emit();
}

/** 停：放的那首也忘掉。 */
export function stop() {
  if (!current) return;
  current = null;
  audio.pause();
  audio.removeAttribute('src');
  audio.load();                                            // 真的放下这个文件，不在后台接着下载
  emit();
}

/** 暂停在原处 / 接着放（比较区按空格用）。 */
export function pause() {
  audio.pause();
  emit();
}
export function resume() {
  if (!current) return;
  audio.play().catch(() => {});
  if (!frame) frame = requestAnimationFrame(tick);
  emit();
}

/** 音量 0～1。 */
export function setVolume(v) {
  audio.volume = Math.min(1, Math.max(0, v));
}

audio.addEventListener('ended', stop);
audio.addEventListener('playing', () => { if (!frame) frame = requestAnimationFrame(tick); });
audio.addEventListener('error', () => {
  if (!current || !audio.getAttribute('src')) return;
  stop();
  errorListeners.forEach((fn) => fn('这首的音频放不了：文件可能坏了，或者刚被挪走了'));
});
