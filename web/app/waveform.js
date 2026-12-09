/* 波形：峰值从服务拿（120 个 0~100），画成一根根竖条（条宽、条距是 DESIGN.md 的令牌，两头圆，最安静处留一个圆点）。
   一首滚到眼前、而且宽得放得下波形时才去拿（窄窗口里波形是收起的，就不拿）；窗口变宽变窄时按新宽度重画。 */
import { esc, token } from './dom.js';
import { loadPeaks } from './api.js';

const cache = new Map();                              // 歌的 id → 拿峰值的 Promise（失败的也留着，刷新页面才重拿）
const tracked = new Map();                            // 一块区域（列表、比较区）→ 正在看着的波形

export const waveHtml = (id) => `<div class="waveform is-pending" data-id="${esc(id)}" aria-hidden="true">`
  + '<div class="waveform-base"></div><div class="waveform-played"></div><span class="waveform-hover"></span><span class="waveform-head"></span></div>';

function resample(peaks, n) {
  if (n <= peaks.length) {
    return Array.from({ length: n }, (_, i) => {
      const a = Math.floor((i * peaks.length) / n), b = Math.max(a + 1, Math.floor(((i + 1) * peaks.length) / n));
      return Math.max(...peaks.slice(a, b));
    });
  }
  return Array.from({ length: n }, (_, i) => {
    const x = (i * (peaks.length - 1)) / (n - 1), a = Math.floor(x), f = x - a;
    return peaks[a] * (1 - f) + peaks[Math.min(peaks.length - 1, a + 1)] * f;
  });
}

function draw(el, peaks, w, h) {
  const BAR = token('--spacing-waveform-bar'), GAP = token('--spacing-waveform-bar-gap');
  const step = BAR + GAP, n = Math.floor((w + GAP) / step);
  const rects = resample(peaks, n).map((v, i) => {
    const y = Math.round((h - Math.max(BAR, Math.round((v / 100) * h))) / 2);  // 上下对称，最矮也是一个圆点
    return `<rect x="${i * step}" y="${y}" width="${BAR}" height="${h - y * 2}" rx="${BAR / 2}"/>`;
  }).join('');
  const svg = `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">${rects}</svg>`;
  el.querySelector('.waveform-base').innerHTML = svg;
  el.querySelector('.waveform-played').innerHTML = svg;
}

function update(el) {
  const w = Math.floor(el.clientWidth), h = Math.round(el.clientHeight);
  if (!el.isConnected || !el.near || !w || !h || el.drawnWidth === w) return;
  const id = el.dataset.id;
  if (!cache.has(id)) cache.set(id, loadPeaks(id));
  cache.get(id).then((peaks) => {
    if (el.drawnWidth === w) return;
    el.drawnWidth = w;
    draw(el, peaks, w, h);
    el.classList.remove('is-pending');
  }, (err) => {
    el.classList.replace('is-pending', 'is-failed');
    el.title = `波形没生成出来：${err.message}`;
  });
}

const near = new IntersectionObserver((entries) => entries.forEach((e) => {
  e.target.near = e.isIntersecting;
  update(e.target);
}), { rootMargin: '200px 0px' });
const sized = new ResizeObserver((entries) => entries.forEach((e) => update(e.target)));

/** 播放进度：波形播过的部分变朱红、播放头走到这里（frac 0～1）。 */
export const setProgress = (el, frac) => el.style.setProperty('--p', `${Math.max(0, Math.min(1, frac)) * 100}%`);

/** 一块区域重画过之后调一次：开始看着里面的波形（之前看着的那批不再管）。 */
export function hookWaves(root) {
  for (const el of tracked.get(root) || []) {
    near.unobserve(el);
    sized.unobserve(el);
  }
  const els = [...root.querySelectorAll('.waveform')];
  els.forEach((el) => {
    near.observe(el);
    sized.observe(el);
  });
  tracked.set(root, els);
}
