<p align="center">
  <img src="docs/brand/logo-readme.png" alt="ViceCut 标志：棕榈树和越南斗笠，背景是 Vice City 的日落" width="280">
</p>

<h1 align="center">ViceCut</h1>

<p align="center">
  <strong>用 AI 找 GTA VI 的高光片段，剪成带越南语字幕的 9:16 竖屏。</strong><br>
  自托管、开源、没有遥测。每一条都先在网页工作室里看过，再决定要不要发出去。
</p>

<p align="center">
  <a href="https://github.com/khangbuiquoc203/vicecut/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/khangbuiquoc203/vicecut/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://scorecard.dev/viewer/?uri=github.com/khangbuiquoc203/vicecut"><img alt="OpenSSF Scorecard" src="https://api.scorecard.dev/projects/github.com/khangbuiquoc203/vicecut/badge"></a>
  <a href="https://pypi.org/project/vicecut/"><img alt="PyPI" src="https://img.shields.io/pypi/v/vicecut.svg?logo=pypi&logoColor=white"></a>
  <a href="https://github.com/khangbuiquoc203/vicecut/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/khangbuiquoc203/vicecut.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <img alt="Python 3.12 | 3.13" src="https://img.shields.io/badge/python-3.12%20%7C%203.13-3776AB.svg?logo=python&logoColor=white">
  <img alt="Windows, macOS, Linux" src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-555.svg">
  <a href="#docker"><img alt="Docker" src="https://img.shields.io/badge/docker-compose-2496ED.svg?logo=docker&logoColor=white"></a>
</p>

<p align="center">
  <a href="#quick-start">开始使用</a> ·
  <a href="#demo">看看效果</a> ·
  <a href="docs/getting-started.md">入门（英文）</a> ·
  <a href="docs/configuration.md">配置（英文）</a> ·
  <a href="README.md">English</a> ·
  <a href="README.vi.md">Tiếng Việt</a>
</p>

---

ViceCut 跑在你自己的电脑上，盯着越南的 GTA 6 圈子。你选频道。它去翻这些频道已经结束的直播和已上传的视频，找出值得拿出来的片段，剪成竖屏：越南语逐字字幕，开头几帧再加一句短 hook。你点头之前，什么都不会进 TikTok 队列。模型都在本地跑。名字轻轻带一点 Vice City。


<h2 id="demo">看看效果</h2>

<p align="center">
  <img src="docs/images/review.gif" alt="在 ViceCut Studio 里审一条片子：看将要发出去的文案，改字幕说明，通过，再看下一条" width="800">
</p>
<p align="center"><em>打开一条片子，按它真正会发出去的样子读文案，改一改，通过，然后看下一条。</em></p>

<p align="center">
  <img src="docs/images/scan.gif" alt="在 ViceCut Studio 里粘贴 YouTube 链接，并在任务页跟着每一个阶段" width="800">
</p>
<p align="center"><em>贴上一个 YouTube 链接，看扫描从第一个信号走到剪好的片子。</em></p>

<p align="center">
  <img src="docs/images/keyboard.gif" alt="用键盘操作 ViceCut Studio：命令面板，片子表格，J、K、L 播放，N 下一条，A 通过，以及快捷键列表" width="800">
</p>
<p align="center"><em>审片大多在键盘上完成：Ctrl/Cmd+K 跳转，J/K/L 拖进度，N 下一条，A 通过，? 看全部快捷键。</em></p>

> 这一页的图都来自演示模式（`vicecut serve --demo`）。主播和片子是编的，画面是 ffmpeg 画的测试图，不会去连 YouTube、Ollama 或 TikTok。工作室界面是英文。Hook、字幕、说明和话题标签仍是越南语，因为观众读的是越南语。


## 它做什么

- 🔎 **找越南语的 GTA 6 视频。** 它扫你关注的频道里已经结束的直播和已上传的视频。在 Discover 页，你也可以让它去 YouTube 搜本周的越南语 GTA 6 视频。不是越南语、或者跟 GTA 6 无关的，它会放过。每条视频只扫一次。YouTube 若把视频挡在登录后面，ViceCut 会把它放到一边，不再反复重试。
- ⚡ **找高光不只靠聊天。** 聊天回放（相对这条直播平时的节奏突然变密，以及越南语的嗨词，比如 `vãi`、`=))`）、评论里的时间戳、YouTube 的 Most Replayed 曲线，还有响度。没有聊天的时候，本地模型会去读主播自己的话，找反应、翻车和玩笑。只有这些段落会被下载。
- 🧠 **用本地模型来裁，也用它来写。** Whisper 转写。Ollama 里的模型把每条片子裁到那个瞬间，打 0 到 10 分，再用梗图的口气写越南语 hook、说明和话题标签。视觉模型会看画面是不是真的在玩游戏。默认大概是每小时视频出五条、每条 30–45 秒。
- 📱 **做成 9:16。** 有摄像头就放在上面，下面是游戏画面，或者用模糊背景。逐字字幕、hook、主播署名，响度 −14 LUFS。显卡能用 NVENC 就会用。
- ✅ **最后算不算数，由你说。** 每条片子都等在审片里。你可以撤销、跳到下一条，并按它真正会发出去的样子读文案。发布可以随时暂停，失败的也可以再试。
- 🖥️ **日常用的工作室。** 浅色和深色主题，命令面板（Ctrl/Cmd+K）可以跳到某一页，或直接扫你贴进去的链接。审片键：A 通过，R 拒绝，J/K/L 在片子里移动，N 下一条。片库可以是静帧，也可以是表格。还有首次向导、按你的系统给出修法的健康检查、带实时进度和日志的任务，以及主播、账号和设置。设置在引擎跑着的时候也能改。
- 💾 **看着磁盘。** 数据文件夹有上限，默认 50 GB。满了以后，最早做完的片子先把文件让出来。还在等你看的片子不会被动。
- 🎥 **直播录制默认关着。** 打开 `live.enabled` 之后，直播可以录进环形缓冲，并按当时的聊天突发来剪。
- 📤 **发布仍是试验功能。** TikTok 可以走你登录过的浏览器，也可以走官方 API。默认只把文件写到一个文件夹。

## 截图

| | |
|---|---|
| ![仪表盘：今天要你看的、最新片子和正在跑的任务](docs/images/dashboard.png) | ![审片：视频、AI 的理由，以及将要发出去的文案](docs/images/clip-review.png) |
| ![片子：ViceCut 做出的全部，按状态，静帧](docs/images/clips.png) | ![片库表格：hook、频道、分数、时长、日期](docs/images/clips-table.png) |
| ![命令面板：跳到某一页，或扫贴进来的 YouTube 链接](docs/images/palette.png) | ![全部快捷键，按 ? 打开](docs/images/shortcuts.png) |
| ![Discover：本周的 GTA VI 视频，按被看的速度排成一列](docs/images/discover.png) | ![任务页上的一次扫描，一个阶段一个阶段](docs/images/jobs.png) |
| ![发布：队列，可以重试，也可以暂停](docs/images/publishing.png) | ![设置 > 存储：数据文件夹和它的上限](docs/images/storage.png) |
| ![浅色主题：仪表盘](docs/images/dashboard-light.png) | ![浅色主题：正在审的一条](docs/images/clip-review-light.png) |
| ![手机上：仪表盘打开了“更多”，以及一条正在审的片子](docs/images/phone.png) | ![设置向导检查系统，并给出修法](docs/images/wizard-system.png) |

<h2 id="quick-start">开始使用</h2>

<h3 id="docker">Docker（三条命令）</h3>

```bash
git clone https://github.com/khangbuiquoc203/vicecut.git && cd vicecut
cp .env.example .env            # 打开 .env，把 VICECUT_PASSWORD 设成一长串
docker compose up -d            # 工作室在 http://127.0.0.1:8080
```

打开 <http://127.0.0.1:8080>，用这个密码登录，然后跟着向导走。它会检查这台机器，带进度条下载模型，最后做一条试剪。Compose 也会拉起一个 Ollama 容器。NVIDIA 显卡的话，把 `docker-compose.yml` 里的 `deploy` 那段注释打开。你的文件在 `./workspace`。

也有现成镜像，amd64 和 arm64 都有：`docker pull ghcr.io/khangbuiquoc203/vicecut:0.1`（或 `:latest`）。想用它就在 `docker-compose.yml` 的 `vicecut` 服务上写 `image: ghcr.io/khangbuiquoc203/vicecut:0.1`，并把 `build` 那行删掉。

### 先试，不接任何真服务

```bash
pip install -e ./python
vicecut serve --demo           # http://127.0.0.1:8080，模拟数据，不调用真服务
```

`vicecut serve --demo --first-run` 会表现得像刚装好，方便你把向导走一遍。

### 装在自己的机器上

需要 Python 3.12 或更新、ffmpeg 6 或更新（要有 libass 和 libx264），以及 [deno](https://deno.com)。yt-dlp 连 YouTube 时要用它。Node.js 20 或更新只在构建网页界面时需要。[Ollama](https://ollama.com) 值得装，能画出越南语声调符号的字体也值得有。

```bash
git clone https://github.com/khangbuiquoc203/vicecut.git && cd vicecut
python -m venv .venv && source .venv/bin/activate        # Windows：.venv\Scripts\activate
pip install -e ./python
cd web && npm ci && npm run build && cd ..               # 网页界面构建一次
vicecut serve                                           # → http://127.0.0.1:8080
```

已经带上网页界面的 wheel（不用 Node.js）可以用 `python python/scripts/build_release.py` 打出来，也可以从 [GitHub Release](https://github.com/khangbuiquoc203/vicecut/releases/latest) 下。之后交给向导。长说明在 [docs/getting-started.md](docs/getting-started.md)（英文）。

### 用 pipx（不用 Node.js，也不用克隆仓库）

```bash
pipx install vicecut                                   # 来自 PyPI，网页界面已经在里面
vicecut serve
```

pipx 只装 ViceCut。ffmpeg、deno 和 Ollama 仍要从系统里来。向导会告诉你缺什么、怎么装。

**Windows 加 NVIDIA 显卡：** `uv pip install -e "./python[gpu]"` 会补上 Whisper 需要的 cuBLAS 和 cuDNN。然后 `winget install Gyan.FFmpeg`、`winget install DenoLand.Deno`、`winget install Ollama.Ollama`。在终端里运行 `. .\python\scripts\env.ps1`，把剩下的环境补上。

## 需要什么样的机器？

向导会看这台机器，再建议模型。下面就是它用的那张表。

| 你的机器 | 语音模型 | AI 模型（Ollama） | 说明 |
|---|---|---|---|
| CPU，内存不到 8 GB | `base`（int8） | `qwen2.5:3b-instruct` | 慢；同时最多录 2 路直播 |
| CPU，内存 8–16 GB | `small`（int8） | `qwen2.5:7b-instruct` | 默认 |
| CPU，内存超过 16 GB | `small` | `qwen2.5:7b-instruct` | |
| NVIDIA 显卡，显存 6–12 GB | `medium`（float16，CUDA） | `qwen2.5:7b-instruct` | |
| NVIDIA 显卡，显存 12 GB 以上 | `large-v3`（float16，CUDA） | `qwen2.5:14b-instruct` | 质量最好 |
| 没有 Ollama | 任意 | 没有：按聊天热度排序 | 能用，挑出来的会弱一些 |

没有聊天回放的视频还会用 `large-v3-turbo` 整段转写（`moments.speech_model`）。画面检查用视觉模型（`ai.vision_model`，默认 `gemma3:12b`，留空就关掉）。在 16 GB 的 RTX 4060 Ti 上跑 `qwen2.5:14b-instruct`，一条 55 分钟的上传视频，9.5 分钟做出 5 条片子。模型再小一点会更快，挑的片段和 hook 会糙一点。

镜像、模型和录像加起来不小，留出大约 20 GB 空闲磁盘。Docker 镜像本身大约 3.6 GB。

## 配置

几乎所有旋钮都在网页里的 **设置**。值存在数据库里，能热生效的会在引擎还在跑的时候生效。[docs/configuration.md](docs/configuration.md) 列出每一项的默认值和界限。那一页是从代码生成的。`config.toml` 只在第一次运行时读入。密钥（API key、token，以及可选的 YouTube cookies）可以在界面里写入，写完不会再显示出来。它们也可以来自环境变量（`.env.example`）。

## 密码

工作室绑在 `127.0.0.1`。如果要让另一台机器访问（Docker 就是这样），先设密码。没有密码，服务器不会启动：

```bash
vicecut set-password            # 也可以设 VICECUT_PASSWORD，或在界面里打开 设置 > 系统
vicecut serve --host 0.0.0.0
```

如果它会出现在你不信任的网络上，前面加一层带 TLS 的反向代理。见 [SECURITY.md](SECURITY.md)。

## 常见问题

**YouTube 说 "Sign in to confirm you're not a bot"。** ViceCut 不会去绕过这句话。等一等再试，更新 yt-dlp（`pip install -U yt-dlp`），或者在 **设置 > Live** 里交给它 **你自己的** 账号 cookies（一个 `cookies.txt`，或一个浏览器名）。这些 cookies 就是你的 YouTube 会话，不要外传。更多说明在 [docs/troubleshooting.md](docs/troubleshooting.md)（英文）。

**一定要有显卡吗？** 没有也能跑。转写在显卡上会快很多。用 CPU 时，语音模型留在 `small` 或 `base`，同时录的直播也少一点。

**Windows 和 macOS 能用吗？** 能。CI 在 Windows、macOS 和 Linux 上跑测试，Python 是 3.12 和 3.13。Windows 上你仍然需要 ffmpeg、deno 和 Ollama（上面那三条 `winget`）。Docker 能跑的地方，它就能跑。

**会自动发出去吗？** 只有你打开发布才会。默认是把片子和文案写到 `data/dry-run/`。发布本身是试验功能，下一节就是讲这个。

**我的数据在哪？** 在 `data/`。用 Docker 时是 `./workspace/data`：数据库、片子、录像、密钥库和浏览器配置。不会往作者那里送任何东西。ViceCut 没有遥测。

**8080 端口被占了。** `vicecut serve --port 8081`，或者改 `docker-compose.yml` 里对外的端口。

## 发到 TikTok（试验）

两种发布方式都是试验。维护者没有在线上站点验证过，而且默认都是关的。

- **浏览器。** `vicecut tiktok-login main` 会打开一个真的浏览器窗口。你自己登录。会话留在 `data/browser-profiles/main/`。TikTok 改了页面的话，要改的选择器在 `config.toml` 的 `[tiktok_browser] selectors`。
- **官方 API。** 在 developers.tiktok.com 建一个应用，勾上 Login Kit 和 Content Posting API。重定向 URI 填 `http://localhost:8765/callback`，把 client key 和 secret 放到 设置 > 发布（或 `.env`），然后运行 `vicecut tiktok-auth main`。还没通过 TikTok 审核的应用只能私下发布。

用程序去开浏览器，可能违反 TikTok 的条款，账号也可能被限制。ViceCut 不会伪造浏览器指纹，也不会绕过验证码。量保持小一点。默认是一天 6 条，两条之间隔 90 分钟。

## 命令行

同一套事也可以不打开工作室：`vicecut run`（找、扫、剪、打分、渲染、排队、发布）、`vicecut scan-vod <url>`、`vicecut queue`、`vicecut approve <id>`、`vicecut rehook <clip>`、`vicecut status`。其余的看 `vicecut --help`。

## 开发

```bash
(cd python && ruff check . && ruff format --check . && mypy && lint-imports && pytest)
(cd rust && cargo fmt --all --check && cargo clippy --workspace --all-targets && cargo test --workspace)
cd web && npm run typecheck && npm run lint && npm run depcruise && npm run test:coverage && npm run build
cd web && npm run build-storybook && npm run test:e2e
```

先读 [CONTRIBUTING.md](CONTRIBUTING.md)、[docs/development.md](docs/development.md)、[docs/architecture.md](docs/architecture.md)，以及 [ADR](docs/adr/)。这些文档是英文。

## 已知限制

- 碰到真 YouTube 和真 TikTok 的部分（yt-dlp、chat-downloader、Playwright、TikTok API）在 CI 里是用模拟数据测的。0.1.0 之前，扫已经结束的视频也在真实的越南语 GTA 6 视频上手动试过。发到 TikTok 没有试过。
- 年龄限制的视频，以及 YouTube 用机器人检查挡住的视频，只能用你自己的 cookies 来扫。
- YouTube 的 HLS 链接几小时后会过期。录制器会再要一条新的，但很长的直播仍可能出现缺口。
- 不支持 Facebook Gaming、TikTok Live 和 Twitch。要加一个平台，就为 `LiveFinder`、`LiveChatSource` 和 `Recorder` 这几个端口写适配器。
- 设置里的说明文字只有英文。网页界面还没有越南语翻译。

## 声明

ViceCut 以源代码的形式发布，给想读它、或想自己跑它的人，也给学习用。维护者不会拿它去跑别人的视频，也不会去发片子。MIT 许可只覆盖代码。它不给任何人剪辑或转发一条直播的权利。你要是跑了这个程序，版权和平台条款由你来处理。用自动化浏览器发到 TikTok，可能违反 TikTok 的条款，账号也可能被限制。ViceCut 不绕过验证码、机器人检查或浏览器指纹，添加这类能力的改动也不会被接受。它与 Rockstar Games、YouTube、Google、TikTok、ByteDance 没有隶属关系。全文在 [DISCLAIMER.md](DISCLAIMER.md)（英文）。

## 许可

这个仓库里的源代码使用 [MIT](LICENSE)。Grand Theft Auto、YouTube 和 TikTok 是各自所有者的商标。细节，以及 ViceCut 所用库的许可，在 [NOTICE.md](NOTICE.md)。
