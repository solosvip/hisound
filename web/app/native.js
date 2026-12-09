/* 在 Mac App 里打开时（规格-05）：App 一打开页面就给 <html> 加上 is-app，并留好跟 App 说话的通道（hisound）。
   在浏览器里打开时 inApp 是 false，tellApp 什么都不做。 */
export const inApp = document.documentElement.classList.contains('is-app');

/** 告诉 App 一件事（比如 { type: 'drag', ids }：要拖出窗口的是哪几首）。 */
export function tellApp(message) {
  window.webkit?.messageHandlers?.hisound?.postMessage(message);
}
