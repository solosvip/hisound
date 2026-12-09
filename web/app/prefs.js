/* 记在这台电脑浏览器里的小设置（看音乐还是音效、试听音量这类），存不了时（隐私模式）就当没存。 */
const KEY = 'hisound.prefs';

function read() {
  try {
    const v = JSON.parse(localStorage.getItem(KEY));
    return v && typeof v === 'object' ? v : {};
  } catch {
    return {};
  }
}

export const getPref = (name, fallback) => read()[name] ?? fallback;

export function setPref(name, value) {
  try {
    localStorage.setItem(KEY, JSON.stringify({ ...read(), [name]: value }));
  } catch {
    /* 存不了就算了，下次打开用默认值 */
  }
}
