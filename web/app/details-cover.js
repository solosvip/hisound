/* 详情框里换封面（工单-018，规格-02）：大封面下面「换一张」（开着封面池才有）和「选图片…」，把图片从访达拖到大封面上也行。
   换了的先在框里预览；点保存时详情框用 chosen() 拿到这张的编号去换，点取消什么都不变。曲库里的文件一律不碰。 */
import { $ } from './dom.js';
import { coverImageUrl, shuffleCover, uploadCover } from './api.js';

const MAX_IMAGE = 30 * 1024 * 1024;                        // 和服务的上限一样：太大的不用传上去再被拒
const calm = matchMedia('(prefers-reduced-motion: reduce)');

/** 封面下面那一行按钮，放在 .details-cover 后面。pool：开着封面池才有「换一张」。 */
export const coverToolsHtml = (pool) => `<div class="details-cover-tools">
    ${pool ? '<button class="button-ghost" data-act="shuffle">换一张</button>' : ''}<button class="button-ghost" data-act="pick">选图片…</button>
    <input type="file" accept="image/*" tabindex="-1" hidden></div>`;

const hasFiles = (e) => [...(e.dataTransfer?.types || [])].includes('Files');

/** 接上框里封面的按钮和拖图：card 是详情框，scrim 是它后面的遮罩，songId 是这首的编号。
    onError(一句话) 出错时说（空字符串是清掉）；saving() 回 true 时（正在保存）不再换图。
    回 { chosen() }：等手上这次换图做完，回预览着的那张的编号（没换过是 null）；这次换图没成就抛出原因，保存不能当没事。 */
export function coverPicker(card, scrim, songId, { onError, saving }) {
  const cover = $('.details-cover', card), file = $('input[type="file"]', card);
  const seen = [];                                         // 这次框里看过的：「换一张」不再给它们
  let image = null, failed = null, pending = Promise.resolve();

  /** 先把这张图下载好（换图途中封面一明一暗），再停下明暗、盖在旧的上面淡入，淡入完拿掉旧的。 */
  const load = (id) => new Promise((resolve, reject) => {
    const img = new Image();
    img.alt = '';
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('这张图显示不出来，换一张试试'));
    img.src = coverImageUrl(id);
  });

  function reveal(img) {
    const old = [...cover.children];
    const drop = () => old.forEach((el) => el.remove());
    img.className = 'is-entering';
    cover.append(img);
    img.getBoundingClientRect();                           // 先按透明画一帧，去掉类名才有淡入
    img.classList.remove('is-entering');
    if (calm.matches) return drop();
    img.addEventListener('transitionend', drop, { once: true });
    img.addEventListener('transitioncancel', drop, { once: true });
  }

  function setLoading(on) {
    cover.classList.toggle('is-loading', on);
    cover.setAttribute('aria-busy', String(on));
  }

  function take(get) {
    if (cover.classList.contains('is-loading') || saving()) return;   // 上一张还没换好，或者正在保存
    onError('');
    setLoading(true);
    pending = (async () => {
      try {
        const id = await get();
        seen.push(id);
        const img = await load(id);
        setLoading(false);                                 // 明暗是透明度动画，不先停下，淡入就不会动
        reveal(img);
        image = id;
        failed = null;
      } catch (e) {
        failed = e;
        onError(e.message);
      } finally {
        setLoading(false);
      }
    })();
  }

  function useFile(f) {
    if (!f) return;
    if (f.type && !f.type.startsWith('image/')) return onError('这不是图片：只能用图片做封面');
    if (f.size > MAX_IMAGE) return onError('图片太大了，最多 30 MB');
    take(() => uploadCover(f));
  }

  card.addEventListener('click', (e) => {
    const act = e.target.closest('[data-act]')?.dataset.act;
    if (act === 'shuffle') take(() => shuffleCover(songId, seen));
    if (act === 'pick') file.click();
  });
  file.addEventListener('change', () => {
    useFile(file.files[0]);
    file.value = '';                                       // 同一张再选一次也要算
  });

  cover.addEventListener('dragover', (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = 'copy';
    cover.classList.add('is-over');
  });
  cover.addEventListener('dragleave', (e) => { if (!cover.contains(e.relatedTarget)) cover.classList.remove('is-over'); });
  cover.addEventListener('drop', (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    cover.classList.remove('is-over');
    useFile(e.dataTransfer.files[0]);
  });
  // 图片放在框里别处、框外面：不让浏览器打开这张图把页面换掉
  scrim.addEventListener('dragover', (e) => {
    if (!hasFiles(e) || cover.contains(e.target)) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = 'none';
  });
  scrim.addEventListener('drop', (e) => { if (hasFiles(e)) e.preventDefault(); });

  return {
    async chosen() {
      await pending;
      if (failed) throw failed;
      return image;
    },
  };
}
