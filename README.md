# hiSound

给剪视频的人用的本机音乐库工具：把整理好的音乐摆成一排，鼠标移上去就从头试听，挑中了在访达里显示，拖进剪映或剪辑软件。

> **状态：早期原型。** 网页界面已经按设计规范重做好（列表、情绪、比较区、音效库、添加音乐），有 Mac App（窗口里是同一个页面）。下面「现在能做什么」只写已经能用的部分。

A local music-library browser for video editors: hover a track to audition it from the start, reveal the file in Finder, drag it into your editor. Early prototype, macOS only. See [English summary](#english) below.

## 现在能做什么

- 浏览曲库：一行一首，序号、封面、歌名、歌手、时长和波形；按最近入库、歌名、歌手、时长排序；搜歌名和歌手（`/` 或 ⌘F）
- 鼠标悬停自动从头试听，离开即停（可关、可调音量）；点波形跳到那里接着听
- 星标：加了星标的歌在每个列表里都排在最前面，记录保存在本机
- 最近添加：只看入库 30 天以内的歌
- 情绪：自己新建、改名、删除情绪，把歌拖到情绪上归类，点一个情绪只看这一类
- 比较区：把最多 6 首候选拖进底部的比较区，按 1～6 切到第几首，接着同一个时间位置播放，比同一段哪首更合适
- 多选：按住 ⌘ 点选几首、按住 ⇧ 点选一段；在选中的歌上点右键，一起加星标、放进情绪、加入比较区或在访达中显示
- 详情和封面：右键一首「详情和封面…」，看专辑、发行日期、文件、来源；改歌名、歌手、专辑（改之前先另存一份，能一键恢复识别时的详情）；
  换封面：「换一张」从封面池里随机换，「选图片…」或把图片拖到大封面上用自己的图，点保存才换（换了的封面记在 `data/cover-pool/`，不改曲库）
- 添加音乐：顶栏「添加音乐」，或从访达把音频文件拖进窗口；也可以点框里的「剪映缓存」，把剪映里用过、曲库里还没有的歌（按内容比）一次列出来。
  hiSound 先认出歌名、歌手、专辑和封面，你勾好再「加进曲库」：复制一份进曲库，原文件不动；没认出来的边听边填歌名歌手。
  曲库里已经有的（哪怕换了文件名）不会重复加。认过的结果记在 `data/import-results.json`，同一个文件不再问第二遍
- 拖出去用：把一首直接拖到剪映、访达或桌面；也可以在访达中显示，定位到音频文件
- 每首歌的波形（由 ffmpeg 解码生成，缓存在本机）
- 音效库：左上角切到「音效」，列出音效库文件夹里的音效。第一层文件夹是大类、第二层是小类（规格-06），左边栏点大类展开小类，
  直接放在音效库里的算「未分类」，「待整理」是新放进来还没整理的；搜索也搜分类和文件夹名。
  和歌一样悬停试听、点波形跳着听、排序、星标（按声音内容记，改名、挪文件夹不丢）、右键菜单、拖进剪映或在访达中显示、永久删除。hiSound 不改、不挪音效库里的文件；
  只有你确认永久删除的音效才从磁盘上删掉那一个文件（不进废纸篓、无法恢复，`data/deleted.log` 里记一行）
- 永久删除：每首的删除按钮、右键菜单或 ⌫，确认后从磁盘上删掉这首歌的整个文件夹（音频、封面、详情），**不进废纸篓、无法恢复**；`data/deleted.log` 里记一行删了哪首

## 快速开始

需要 macOS、Python 3（只用标准库）和 [ffmpeg](https://ffmpeg.org/)（生成波形用，`brew install ffmpeg`）。

```bash
git clone https://github.com/solosvip/hisound.git
cd hisound
python3 -I server/server.py /path/to/your/library
```

然后用浏览器打开 <http://127.0.0.1:4391/>。服务只监听本机（127.0.0.1），不联网。曲库路径也可以用环境变量 `HISOUND_LIBRARY` 指定。

左上角可以切「音乐｜音效」（音效库放在哪见下面「音效库」）。在浏览器里把一首从列表拖到剪映、访达或桌面，放下的是这首歌的一份副本，要用 Chrome；
用下面的 Mac App 拖出去的是曲库里的原文件，选中几首就拖几个。

### Mac App（推荐）

不用开终端和浏览器：双击 hiSound 打开一个窗口，里面是同一个页面；打开时自己启动服务，关掉窗口就退出、服务跟着停。

```bash
python3 scripts/app/build_app.py --install   # 做出 hiSound.app，放进 ~/Applications（要 Xcode 或 Command Line Tools）
```

- 第一次打开让你选曲库文件夹，以后记住；菜单「hiSound › 换曲库文件夹…」可以换，「看服务日志」打开 `data/server.log`。
- 程序文件夹在「文稿」里的话，macOS 会问一次能不能访问「文稿」，点「允许」（每次重做 App 可能要再点一次）。
- App 用的是这个程序文件夹里的服务和网页（`docs/adr/0001-…`）：更新代码后重开 App 就是新的；只有 `app/` 里的 Swift 改了、或程序文件夹挪了地方，才要重新运行上面那条命令。
- 4391 上已经有 hiSound 在跑（比如在终端里开的），App 直接用它，退出时也不停它。服务被停掉后，App 等三秒，没人重开就自己重新启动。
- 要用的 python3 是 3.10 以上的（Homebrew 装的就行）；想指定别的：`defaults write io.github.hisound.app python /path/to/python3`。
- 开发时可以用假曲库打开：`build/hiSound.app/Contents/MacOS/hiSound --library <假曲库> --port 4394 --data <放运行记录的文件夹>`，
  加 `--snapshot <图片.png>` 网页画好后把整个窗口存成一张图。

星标、情绪、本机设置、改详情前的备份、缩略图和波形缓存放在仓库下的 `data/`（已被 `.gitignore` 忽略）；想放别处，设置环境变量 `HISOUND_DATA`。除了你确认过的永久删除、你在详情框里保存的歌名歌手专辑（和「恢复识别时的详情」），hiSound 不改曲库里的任何文件。

### 封面池（可选）

想让每首歌都用你自己攒的一批图做封面：新建 `data/settings.json`，写上图片文件夹，再重启服务。

```json
{"coverPool": "/path/to/图片文件夹"}
```

hiSound 会从这个文件夹（含子文件夹）里给每首歌随机分一张，分了就不再变：

- 分到的图另存一份在 `data/cover-pool/`。以后文件夹里的图挪动、改名、删掉，或者加了新图，已经分好的封面都不变。
- 先分还没用过的图，全分完了再从用得最少的里分；认图看内容不看文件名，挪过、改过名的图不会再分给别的歌。
- 曲库里的文件不动。删掉这项设置、重启，就恢复显示歌曲自带的封面；分配记录还留着，再设回来，每首还是原来那张。
- 换成另一个文件夹时，已经分好的歌不变，只有新歌从新文件夹里分。想让所有歌重新分一遍，删掉 `data/cover-pool/` 再重启
  （你在详情框里自己换过的封面也会一起没了）。
- 在详情框里自己换过的封面（「换一张」挑的或你自己的图）以后不再变，删掉这项设置也还显示它。

### 剪映缓存在别处（可选）

框里的「剪映缓存」默认找剪映专业版的 `~/Movies/JianyingPro/User Data/Cache/music`。剪映装在别处的话，在 `data/settings.json` 里加一项再重启服务：

```json
{ "jianyingMusic": "~/某个文件夹/JianyingPro/User Data/Cache/music" }
```

### 音效库

曲库和音效库并排放在一个「hiSound」文件夹里：`~/Documents/hiSound/音乐` 是曲库，`~/Documents/hiSound/音效` 是音效库（规格-06）。
音效库默认就是曲库旁边的「音效」文件夹。hiSound 不会替你建这个文件夹：自己新建，按「大类/小类/音效」放好，再切到「音效」看。
放在别处的话，在 Mac App 的设置里点音效库的「更换…」（马上生效），或者在 `data/settings.json` 里加一项再重启服务：

```json
{ "sfxLibrary": "~/某个文件夹/音效" }
```

音效库的规范（分类表、起名规则、整理记录、待整理）见 `docs/规格与工单/规格-06｜音效库规范：两层分类、规范起名、整理记录、待整理.md`；
整理工具在 `scripts/sfx/`（`organize.py` 查整理表、算计划、照计划挪、撤回，`preview.py` 做挪之前的预览页，
`checkup.py` 体检：查整个音效库合不合规范、只报告不改文件，`convert.py` 把「待整理」里的新音效转成规范格式；这两个要 ffmpeg）。
第一次读几千个音效要一会儿，音效页会显示读到哪了；读过的时长和指纹记在 `data/sfx-index.json`，以后打开就快了。

音效的时长读一次记在 `data/sfx-index.json`，文件没变就不再读。

## 曲库格式

曲库目录下，**每首歌一个文件夹**，文件夹名就是这首歌的编号：

```
你的曲库/
├── 歌名-歌手/
│   ├── 歌曲详情.json
│   ├── 歌名.m4a
│   └── 封面.jpg
└── ...
```

`歌曲详情.json` 里用到的字段：

| 字段 | 含义 |
|---|---|
| `歌名`、`歌手`、`专辑`、`发行日期` | 显示用 |
| `音频文件`、`封面文件` | 同一文件夹里的文件名 |
| `音频时长秒数` | 时长 |
| `识别时间` | ISO 时间，用作「入库时间」；缺省用文件夹修改时间 |
| `识别方式` | 可选，只用来标注来源 |
| `音频SHA256` | 可选，音频内容的指纹；添加音乐时靠它认「曲库里已经有了」，没写的现算 |

在 hiSound 里添加的歌照原来的识别脚本归档：文件夹名用歌名（重了用「歌名 - 歌手」，再重加「 (2)」），
音频改名成「歌名.扩展名」，封面存成「封面.jpg」这类，详情里另有专辑、唱片公司、Shazam 歌曲编号、原文件路径等。

## 检查与测试

```bash
python3 scripts/check.py
```

一条命令跑全部检查：文件行数、行宽、不该提交的内容（像密钥的字串、忘了删的调试标记、删了留档的规格工单和架构决策）、文档登记、规则文件、会话钩子登记、主线锁约定、设计规范（见下一节）、自动测试（测试会临时启动一个服务，用一个假曲库去问它）、
页面测试（`tests/web/`，要 Node 和 Chrome：用无头 Chrome 打开新页面来测，`tests/web/harness.mjs` 是底座）、Mac App 的编译和 Swift 测试（`app/`，要 Xcode）。需要在 git 仓库里运行。每个 PR 在 GitHub 上自动跑同一条命令（`.github/workflows/check.yml`），平时不用在本机跑。

本机提交时有 git 钩子把关（`.githooks/`）：拦超长的文件和行、像密钥的字串，不许直接在 main 上提交或推送 main。克隆后执行一次 `git config core.hooksPath .githooks` 启用；用 Claude Code 打开项目时会自动启用。

## 设计规范

界面的颜色、字、尺寸、圆角、阴影和每个公用零件，都写在项目根的 `DESIGN.md` 里（开头两行 `---` 之间是令牌，后面是说明）。

```bash
python3 scripts/design/build_tokens.py   # 改了 DESIGN.md 之后运行：重新生成 web/tokens.css（这个文件不要手改）
```

- `web/tokens.css`：由 DESIGN.md 生成的 CSS 变量，如 `--color-primary`、`--list-item-playing-color`。
- `web/components.css`：公用零件的样子，类名和 DESIGN.md 里的零件名一致，只引用上面的变量；框和框里的零件（确认框、详情框、添加音乐框、输入框、勾选框）在 `web/dialogs.css`。
- 检查入口会查三件事：`tokens.css` 是不是由最新的 DESIGN.md 生成的；样式里有没有写死的颜色和尺寸（`scripts/design/check_style.py`）；
  Google 官方工具（`@google/design.md`，要联网）查 DESIGN.md 的格式和每个零件的文字对比度（`scripts/design/lint_design.py`）。

## 问答台

开发中要维护者拍板的事、要比的设计方案、要亲手验收的项目，AI 都做成本机网页：

```bash
python3 scripts/ask/ask.py open <页名>   # 打印本机和手机（Tailscale）地址
python3 scripts/ask/ask.py wait <页名>   # 等维护者点「交给 AI」，然后打印答案
```

页面放在 `项目测试文件/交换区/问答台/<页名>/`（不进仓库），写法照 `scripts/ask/example.json`。

## 隐私

音乐、封面和你的记录都留在你自己的电脑上，仓库里不包含任何音乐或封面图片。
只有一件事会联网：添加音乐时，为了认出歌名歌手，hiSound 用 macOS 自带的 `shazam` 命令从每首中间取最多 12 秒的声音指纹
（一串特征值，不是音频本身），发给 Shazam 的接口，再下载它给的封面。不添加音乐就不联网；同一个文件认过一次就记住，不再发。

## English

hiSound serves a folder of tracks (one sub-folder per track: audio file, cover image, and a `歌曲详情.json` metadata file) through a tiny local web server and a single-page UI.

- Hover a track to audition it from the beginning; leave to stop.
- Star tracks (starred ones sort first in every list), search, sort, see what was added in the last 30 days.
- Make your own moods and drag tracks onto them; put up to 6 candidates in the compare area and switch between them at the same position.
- Drag a track straight into your editor or Finder, or reveal the file in Finder.
- Add music by dropping audio files on the window (or picking new songs from the CapCut/Jianying cache): hiSound identifies them,
  you tick the ones to keep, and they are copied into your library in the same folder format. Originals are never touched.
- A sound-effects library: switch to 音效 (sound effects) to browse a folder of effects, one subfolder per category,
  with the same hover preview, search, stars, drag-out and permanent delete as songs. It defaults to a 音效库 folder next to your library.
- Waveforms are generated with ffmpeg and cached locally.
- A Mac app: `python3 scripts/app/build_app.py --install` builds `hiSound.app` (needs Xcode). It opens the same page in its own window,
  starts and stops the server for you, and drags the original files (several at once) out of the window.
- Your library is never changed, except by songs you add, a permanent delete you confirm, and title/artist/album edits you save (the old details file is backed up and can be restored). The server only listens on `127.0.0.1`.
  Adding music is the only thing that goes online: a short audio fingerprint (not the audio) is sent to Shazam to identify each song.

```bash
python3 -I server/server.py /path/to/your/library   # then open http://127.0.0.1:4391/
```

Requires macOS, Python 3 (standard library only) and ffmpeg. Run `python3 scripts/check.py` for the checks and tests.
The metadata keys are listed in the Chinese section above.

## 协议 / License

[MIT](LICENSE)
