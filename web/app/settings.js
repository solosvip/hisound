/* App 的设置框（规格-05）：只在 Mac App 里有，从左边栏底下的齿轮或菜单「hiSound › 设置…」（⌘,）打开。
   现在一项：曲库——看现在用的是哪个文件夹、在访达中显示、换一个。换是 App 做的：弹出选文件夹的框，
   选好后重开服务、重新载入页面（这个框跟着关掉，列表换成新文件夹里的歌）；取消就什么都不变。
   以后加设置项，一项一段（settings-section），照曲库这段往下排。 */
import { $ } from './dom.js';
import { icon } from './icons.js';
import { openDialog } from './dialog.js';
import { loadSettings } from './api.js';
import { tellApp } from './native.js';
import { toast } from './toast.js';

const HINT = ['hiSound 从这个文件夹读歌，添加的新歌也放进这里。', '换成别的文件夹，列表就换成那里面的歌；两个文件夹里的东西都不动。'];   // 一句一行，不在半句上折

const cardHtml = () => `<div class="dialog-title" id="settings-title">设置</div>
  <section class="settings-section" aria-labelledby="settings-library">
    <div class="settings-label" id="settings-library">曲库</div>
    <div class="settings-folder">
      <span class="settings-folder-icon">${icon('folder')}</span>
      <div class="settings-folder-text"><div class="settings-folder-name"></div><div class="settings-folder-path"></div></div>
      <button class="chip" data-act="reveal">在访达中显示</button>
      <button class="chip" data-act="change">更换…</button>
    </div>
    <p class="settings-hint">${HINT.join('<br>')}</p>
  </section>
  <div class="dialog-actions"><button class="button-primary" data-act="done">完成</button></div>`;

/** 打开设置框。别的框开着时（正在添加音乐、改详情）不打开，免得把那边做到一半的事关掉。 */
export async function openSettings() {
  if ($('.dialog-scrim')) return;
  let settings;
  try {
    settings = await loadSettings();
  } catch (error) {
    return toast(error.message, { error: true });
  }
  if ($('.dialog-scrim')) return;                          // 等服务回话的工夫，别的框开了
  const { card, close } = openDialog({ cls: 'settings-dialog', labelledby: 'settings-title', html: cardHtml() });
  const path = settings.library;
  $('.settings-folder-name', card).textContent = path.split('/').filter(Boolean).pop() || path;
  Object.assign($('.settings-folder-path', card), { textContent: path, title: path });
  card.addEventListener('click', (e) => {
    const act = e.target.closest('[data-act]')?.dataset.act;
    if (act === 'reveal') tellApp({ type: 'revealLibrary' });
    if (act === 'change') tellApp({ type: 'chooseLibrary' });
    if (act === 'done') close(true);
  });
}
