/* App 的设置框（规格-05）：只在 Mac App 里有，从左边栏底下的齿轮或菜单「hiSound › 设置…」（⌘,）打开。
   一项一段（settings-section）：
   - 曲库：看现在用的是哪个文件夹、在访达中显示、换一个。换是 App 做的：弹出选文件夹的框，选好后重开服务、重新载入页面；取消就什么都不变。
   - 音效库（工单-029）：同样三样。换也是 App 弹框选；选好了 App 把路径交回网页（sfxFolderChosen），服务马上换过去，不用重开。
   两个文件夹里的东西都不动。以后加设置项，照这两段往下排。 */
import { $ } from './dom.js';
import { icon } from './icons.js';
import { openDialog } from './dialog.js';
import { loadSettings, revealSfxFolder, setSfxFolder } from './api.js';
import { tellApp } from './native.js';
import { toast } from './toast.js';

/** 每一段：设置里的哪一项、标题、两句说明（一句一行，不在半句上折）、在访达中显示、更换。 */
const SECTIONS = [
  { key: 'library', label: '曲库', hint: ['hiSound 从这个文件夹读歌，添加的新歌也放进这里。', '换成别的文件夹，列表就换成那里面的歌；两个文件夹里的东西都不动。'],
    reveal: () => tellApp({ type: 'revealLibrary' }), change: () => tellApp({ type: 'chooseLibrary' }) },
  { key: 'sfxLibrary', label: '音效库', hint: ['hiSound 从这个文件夹读音效，大类、小类各是一层文件夹。', '换成别的文件夹，音效页就换成那里面的音效；两个文件夹里的东西都不动。'],
    reveal: () => revealSfxFolder().catch((e) => toast(e.message, { error: true })), change: () => tellApp({ type: 'chooseSfxLibrary' }) },
];

const sectionHtml = (s) => `<section class="settings-section" data-key="${s.key}" aria-labelledby="settings-${s.key}">
    <div class="settings-label" id="settings-${s.key}">${s.label}</div>
    <div class="settings-folder">
      <span class="settings-folder-icon">${icon('folder')}</span>
      <div class="settings-folder-text"><div class="settings-folder-name"></div><div class="settings-folder-path"></div></div>
      <button class="chip" data-act="reveal">在访达中显示</button>
      <button class="chip" data-act="change">更换…</button>
    </div>
    <p class="settings-hint">${s.hint.join('<br>')}</p>
  </section>`;

const cardHtml = () => `<div class="dialog-title" id="settings-title">设置</div>${SECTIONS.map(sectionHtml).join('')}
  <div class="dialog-actions"><button class="button-primary" data-act="done">完成</button></div>`;

/** 某一段写上文件夹：名字是最后一层，下面一行是完整位置（太长省略，悬停看全）。 */
function showFolder(card, key, path) {
  const section = $(`.settings-section[data-key="${key}"]`, card);
  if (!section || !path) return;
  $('.settings-folder-name', section).textContent = path.split('/').filter(Boolean).pop() || path;
  Object.assign($('.settings-folder-path', section), { textContent: path, title: path });
}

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
  SECTIONS.forEach((s) => showFolder(card, s.key, settings[s.key]));
  card.addEventListener('click', (e) => {
    const act = e.target.closest('[data-act]')?.dataset.act, section = SECTIONS.find((s) => s.key === e.target.closest('[data-key]')?.dataset.key);
    if (act === 'done') return close(true);
    if (section && (act === 'reveal' || act === 'change')) section[act]();
  });
}

/** App 的选文件夹框选好了新的音效库（folder 是完整路径）：交给服务换过去，设置框开着就写上新位置。换成了回 true。 */
export async function sfxFolderChosen(folder) {
  try {
    const done = await setSfxFolder(folder);
    const card = $('.settings-dialog');
    if (card) showFolder(card, 'sfxLibrary', done.folder);
    return true;
  } catch (error) {
    toast(error.message, { error: true });
    return false;
  }
}
