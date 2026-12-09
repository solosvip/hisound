# hiSound

给剪视频的人用的本机音乐库工具：把整理好的音乐摆成一排，鼠标移上去就从头试听，挑中了在访达里显示，拖进剪映或剪辑软件。

> **状态：早期原型。** 网页界面正在重做（列表视图、情绪分类、比较区），下面「现在能做什么」只写已经能用的部分。

A local music-library browser for video editors: hover a track to audition it from the start, reveal the file in Finder, drag it into your editor. Early prototype, macOS only. See [English summary](#english) below.

## 现在能做什么

- 浏览曲库：封面、歌名、歌手、时长、入库时间，支持搜索和排序
- 鼠标悬停自动从头试听，离开即停（可关、可调音量）
- 星标：加了星标的歌排在最前面，记录保存在本机
- 在访达中显示：一键定位到音频文件，再拖到想用的地方
- 每首歌的波形（由 ffmpeg 解码生成，缓存在本机）
- 永久删除：确认后从磁盘上删掉这首歌的整个文件夹（音频、封面、详情），**不进废纸篓、无法恢复**；`data/deleted.log` 里记一行删了哪首

「添加新歌自动识别」在界面里目前只是演示，不会改动你的曲库。

## 计划中

- 列表视图：一行一首，完整歌名、波形、常驻按钮、多选
- 情绪：自己新建、删除情绪，把歌拖进去分类
- 比较区：把几首候选拖进去，在同一个时间位置来回切换着听
- 换封面、Swift 原生外壳（拖出真实文件）、添加新歌时自动识别

## 快速开始

需要 macOS、Python 3（只用标准库）和 [ffmpeg](https://ffmpeg.org/)（生成波形用，`brew install ffmpeg`）。

```bash
git clone https://github.com/solosvip/hisound.git
cd hisound
python3 -I server/server.py /path/to/your/library
```

然后用浏览器打开 <http://127.0.0.1:4391/>。服务只监听本机（127.0.0.1），不联网。曲库路径也可以用环境变量 `HISOUND_LIBRARY` 指定。

按设计规范重做的新页面正在一块块做，先放在 <http://127.0.0.1:4391/new>（左上角可以切「音乐｜音效」，音效还没做）；做齐后换到首页。

星标、本机设置、缩略图和波形缓存放在仓库下的 `data/`（已被 `.gitignore` 忽略）；想放别处，设置环境变量 `HISOUND_DATA`。除了你确认过的永久删除，hiSound 不改曲库里的任何文件。

### 封面池（可选）

想让每首歌都用你自己攒的一批图做封面：新建 `data/settings.json`，写上图片文件夹，再重启服务。

```json
{"coverPool": "/path/to/图片文件夹"}
```

hiSound 会从这个文件夹（含子文件夹）里给每首歌随机分一张，分了就不再变：

- 分到的图另存一份在 `data/cover-pool/`。以后文件夹里的图挪动、改名、删掉，或者加了新图，已经分好的封面都不变。
- 先分还没用过的图，全分完了再从用得最少的里分；认图看内容不看文件名，挪过、改过名的图不会再分给别的歌。
- 曲库里的文件不动。删掉这项设置、重启，就恢复显示歌曲自带的封面；分配记录还留着，再设回来，每首还是原来那张。
- 换成另一个文件夹时，已经分好的歌不变，只有新歌从新文件夹里分。想让所有歌重新分一遍，删掉 `data/cover-pool/` 再重启。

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

## 检查与测试

```bash
python3 scripts/check.py
```

一条命令跑全部检查：文件行数、行宽、文档登记、规则文件、主线锁约定、设计规范（见下一节）、自动测试（测试会临时启动一个服务，用一个假曲库去问它）、
页面测试（`tests/web/`，要 Node 和 Chrome：用无头 Chrome 打开新页面来测，`tests/web/harness.mjs` 是底座）。需要在 git 仓库里运行。每个 PR 在 GitHub 上自动跑同一条命令（`.github/workflows/check.yml`），平时不用在本机跑。

本机提交时有 git 钩子把关（`.githooks/`）：拦超长的文件和行，不许直接在 main 上提交或推送 main。克隆后执行一次 `git config core.hooksPath .githooks` 启用；用 Claude Code 打开项目时会自动启用。

## 设计规范

界面的颜色、字、尺寸、圆角、阴影和每个公用零件，都写在项目根的 `DESIGN.md` 里（开头两行 `---` 之间是令牌，后面是说明）。

```bash
python3 scripts/design/build_tokens.py   # 改了 DESIGN.md 之后运行：重新生成 web/tokens.css（这个文件不要手改）
```

- `web/tokens.css`：由 DESIGN.md 生成的 CSS 变量，如 `--color-primary`、`--list-item-playing-color`。
- `web/components.css`：公用零件的样子，类名和 DESIGN.md 里的零件名一致，只引用上面的变量。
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

不上传任何东西。音乐、封面和你的记录都留在你自己的电脑上，仓库里不包含任何音乐或封面图片。

## English

hiSound serves a folder of tracks (one sub-folder per track: audio file, cover image, and a `歌曲详情.json` metadata file) through a tiny local web server and a single-page UI.

- Hover a track to audition it from the beginning; leave to stop.
- Star tracks (starred ones sort first), search, sort, reveal the file in Finder.
- Waveforms are generated with ffmpeg and cached locally.
- Read-only toward your library. The server only listens on `127.0.0.1`.

```bash
python3 -I server/server.py /path/to/your/library   # then open http://127.0.0.1:4391/
```

Requires macOS, Python 3 (standard library only) and ffmpeg. Run `python3 scripts/check.py` for the checks and tests. The metadata keys are listed in the Chinese section above. Planned: list view, user-defined moods you drag tracks into, a compare area, a native Swift shell, automatic identification of new tracks.

## 协议 / License

[MIT](LICENSE)
