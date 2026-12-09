/* 详情框（工单-017、018，规格-02）：右键一首「详情和封面…」弹出（DESIGN.md 的 details-dialog）。
   左边大封面，下面换封面的按钮（details-cover.js）；右边歌名、歌手、专辑三个输入框，下面只读的详情（发行日期、时长、入库时间、大小、文件、来源）。
   点保存（或在框里按回车）才改：换了封面就换（记在 hiSound 自己的记录里，不碰曲库）；改了字，服务把新的写进曲库里这首的
   「歌曲详情.json」，改之前先备份。改过的歌左下有「恢复识别时的详情」，一点就回到 hiSound 第一次改它之前的样子。
   这里只管框里的事，改好了用 saved(改好后的这首, 'edit'、'cover' 或 'restore') 告诉调用方，换列表由调用方做。 */
import { $, $$, esc } from './dom.js';
import { openDialog } from './dialog.js';
import { loadDetails, restoreDetails, saveDetails, setCover, thumbUrl } from './api.js';
import { coverPicker, coverToolsHtml } from './details-cover.js';
import { dateLabel, durationLabel } from './library.js';
import { NO_COVER } from './rows.js';

const FIELDS = [['title', '歌名', ''], ['artist', '歌手', '未知歌手'], ['album', '专辑', '没有专辑']];
function sizeLabel(bytes) {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

const field = ([key, label, placeholder], value) => `<label class="text-field" data-field="${key}">
    <span class="text-field-label">${label}</span>
    <input type="text" name="${key}" value="${esc(value)}" placeholder="${placeholder}" maxlength="200" spellcheck="false" autocomplete="off"></label>`;

function cardHtml(song, pool) {
  const cover = song.hasCover ? `<img src="${thumbUrl(song)}" alt="">` : NO_COVER;
  const meta = [['发行日期', song.date || '没写'], ['时长', durationLabel(song.dur)], ['入库时间', dateLabel(song.added)], ['大小', sizeLabel(song.size)]]
    .map(([k, v]) => `<dt class="details-meta-label">${k}</dt><dd>${esc(v)}</dd>`).join('');
  return `<div class="dialog-title" id="details-title">详情和封面</div>
    <div class="details-body"><div class="details-side"><div class="details-cover">${cover}</div>${coverToolsHtml(pool)}</div>
      <div class="details-fields">${FIELDS.map((f) => field(f, song[f[0]] || '')).join('')}</div></div>
    <dl class="details-meta">${meta}<dt class="details-meta-label">文件</dt><dd class="is-wide" title="${esc(song.file)}">${esc(song.file)}</dd>
      <dt class="details-meta-label">来源</dt><dd class="is-wide is-wrap" data-how>${esc(song.src || '')}</dd></dl>
    <div class="error-message" role="alert" hidden><span></span></div>
    <div class="dialog-actions"><button class="button-ghost" data-act="restore" hidden>恢复识别时的详情</button>
      <button class="button-tool" data-act="cancel">取消</button><button class="button-primary" data-act="save">保存</button></div>`;
}

/** 打开这首的详情框。pool：开着封面池（有「换一张」）。
    saved(改好后的这首, how) 在保存或恢复成功、框关上以后调；how 是 'edit'（改了字）、'cover'（只换了封面）或 'restore'。 */
export function openDetails(song, { saved, pool = false }) {
  let busy = false, result = null;
  const { card, scrim, close } = openDialog({
    cls: 'details-dialog', labelledby: 'details-title', html: cardHtml(song, pool),
    holds: () => busy,                                     // 正在保存时 Esc、点遮罩不关：存好了列表要跟着变，出错了要在框里说
    onClose: () => result && saved(...result),
    onKey(e) {
      if (e.key !== 'Enter' || e.target.tagName !== 'INPUT' || e.isComposing) return false;   // 中文输入法选字时的回车不算
      e.preventDefault();
      save();
      return true;
    },
  });
  const input = (key) => $(`input[name="${key}"]`, card);
  const error = $('.error-message', card), restoreButton = $('[data-act="restore"]', card), saveButton = $('[data-act="save"]', card);
  const title = input('title');
  const picker = coverPicker(card, scrim, song.id, { onError: (message) => showError(message), saving: () => busy });
  title.focus();
  title.setSelectionRange(title.value.length, title.value.length);

  function showError(message, key) {
    $$('.text-field', card).forEach((f) => f.classList.toggle('is-error', f.dataset.field === key));
    $('span', error).textContent = message;
    error.hidden = !message;
    if (key) input(key).focus();
  }

  function setBusy(on, label) {
    busy = on;
    saveButton.classList.toggle('is-loading', on && label === 'save');
    saveButton.textContent = on && label === 'save' ? '保存中…' : '保存';
    $$('button, input', card).forEach((el) => { el.disabled = on; });
  }

  /** request() 做完回 [改好后的这首, how]，什么都没改回 null：都是关上框。 */
  async function run(label, request) {
    if (busy) return;
    setBusy(true, label);
    try {
      const done = await request();
      result = done || result;
      close(Boolean(done));
    } catch (e) {
      setBusy(false);
      showError(e.message);
    }
  }

  /** 先改字，再换封面：改字没成就什么都没动。只发真改了的项：详情文件里本来没有的项（比如没写专辑）留空不算改。
      什么都没改就关上，不写曲库。挑的就是现在这张也照样存：存了就记成自己选的，关掉封面池也还是它。 */
  function save() {
    if (busy) return;
    const values = Object.fromEntries(FIELDS.map(([key]) => [key, input(key).value.trim()]));
    if (!values.title) return showError('歌名不能空着', 'title');
    showError('');
    const changed = Object.fromEntries(Object.entries(values).filter(([key, v]) => v !== (song[key] || '')));
    const edit = Object.keys(changed).length > 0;
    run('save', async () => {
      const image = await picker.chosen();                 // 换图还在路上就等它换好
      if (edit) result = [(await saveDetails(song.id, changed)).song, 'edit'];   // 改好了：后面换封面出错、点了取消，列表也要换上新名字
      if (image) {
        try {
          result = [(await setCover(song.id, image)).song, edit ? 'edit' : 'cover'];
        } catch (e) {
          throw edit ? new Error(`歌名、歌手、专辑改好了，封面没换成：${e.message}`) : e;
        }
      }
      return result;
    });
  }

  card.addEventListener('click', (e) => {
    const act = e.target.closest('[data-act]')?.dataset.act;
    if (act === 'cancel') close(false);
    if (act === 'save') save();
    if (act === 'restore') run('restore', async () => [(await restoreDetails(song.id)).song, 'restore']);
  });
  card.addEventListener('input', (e) => e.target.closest('.text-field.is-error')?.classList.remove('is-error'));

  loadDetails(song.id).then((d) => {                       // 改过没有、识别依据的原文：列表里没有，打开时再问一次
    if (!card.isConnected) return;
    if (d.how) $('[data-how]', card).textContent = d.how;
    restoreButton.hidden = !d.edited;
    card.dataset.checked = 'true';
  }).catch(() => {});                                      // 问不到就只显示列表里有的，不能恢复
}
