<p align="center">
  <img src="docs/brand/logo-readme.png" alt="ViceCut logo: a palm tree and a Vietnamese conical hat in front of a Vice City sunset" width="280">
</p>

<h1 align="center">ViceCut</h1>

<p align="center">
  <strong>GTA VI moments, found by AI, cut into 9:16 clips with Vietnamese subtitles.</strong><br>
  Self-hosted, open source, no telemetry. Review every clip in a web studio before it goes anywhere.
</p>

<p align="center">
  <a href="https://github.com/khangbuiquoc203/vicecut/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/khangbuiquoc203/vicecut/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://scorecard.dev/viewer/?uri=github.com/khangbuiquoc203/vicecut"><img alt="OpenSSF Scorecard" src="https://api.scorecard.dev/projects/github.com/khangbuiquoc203/vicecut/badge"></a>
  <a href="https://pypi.org/project/vicecut/"><img alt="PyPI" src="https://img.shields.io/pypi/v/vicecut.svg?logo=pypi&logoColor=white"></a>
  <a href="https://github.com/khangbuiquoc203/vicecut/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/khangbuiquoc203/vicecut.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <img alt="Python 3.12 | 3.13" src="https://img.shields.io/badge/python-3.12%20%7C%203.13-3776AB.svg?logo=python&logoColor=white">
  <img alt="Windows, macOS, Linux" src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-555.svg">
  <a href="#docker-3-commands"><img alt="Docker" src="https://img.shields.io/badge/docker-compose-2496ED.svg?logo=docker&logoColor=white"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#see-it-in-action">Demo</a> ·
  <a href="docs/getting-started.md">Getting started</a> ·
  <a href="docs/configuration.md">Configuration</a> ·
  <a href="README.vi.md">Tiếng Việt</a> ·
  <a href="README.zh.md">中文</a>
</p>

---

ViceCut watches the Vietnamese GTA 6 scene from your own machine. You pick the channels. It goes through their finished livestreams and uploads, finds the moments worth sharing, and cuts them into vertical clips with word-by-word Vietnamese subtitles and a short hook on the opening frames. Nothing is queued for TikTok until you approve it. The models stay local. The name is a small nod to Vice City.

## See it in action

<p align="center">
  <img src="docs/images/review.gif" alt="Reviewing a clip in ViceCut Studio: read the post as it will go out, edit the caption, approve, go to the next clip" width="800">
</p>
<p align="center"><em>Open a clip, read the post the way it would go out, edit it, approve, and move on.</em></p>

<p align="center">
  <img src="docs/images/scan.gif" alt="Scanning a YouTube video in ViceCut Studio and following every stage on the Jobs page" width="800">
</p>
<p align="center"><em>Paste a YouTube link and watch the scan move from the first signal to the finished clips.</em></p>

<p align="center">
  <img src="docs/images/keyboard.gif" alt="ViceCut Studio from the keyboard: the command palette, the clip table, a clip played with J, K and L, N for the next clip, A to approve, and the shortcut list" width="800">
</p>
<p align="center"><em>Most of the review loop is on the keyboard: Ctrl/Cmd+K to jump, J/K/L to scrub, N for the next clip, A to approve, ? for the full list.</em></p>

> The pictures on this page come from demo mode (`vicecut serve --demo`). The streamers and clips are made up, the videos are test patterns drawn by ffmpeg, and nothing calls YouTube, Ollama, or TikTok. The studio is in English. Hooks, subtitles, captions, and hashtags stay in Vietnamese, because that is what the audience reads.

## What it does

- 🔎 **Looks for Vietnamese GTA 6 videos.** It scans finished livestreams and uploads from the channels you follow. On Discover, you can also ask it to search YouTube for this week's Vietnamese GTA 6 videos. A video that is not in Vietnamese, or not about GTA 6, is left alone. Each video is scanned once. If YouTube hides a video behind a sign-in, ViceCut sets it aside and does not keep retrying it.
- ⚡ **Finds moments from more than chat.** Chat replay (bursts against that stream's usual pace, and Vietnamese hype like `vãi` or `=))`), timestamps people leave in comments, YouTube's Most Replayed curve, and loudness. When a video has no chat, a local model reads the streamer's own speech for reactions, fails, and jokes. Only those stretches are downloaded.
- 🧠 **Trims and writes with local models.** Whisper transcribes. An Ollama model trims each clip to the moment, scores it from 0 to 10, and writes a Vietnamese hook, caption, and hashtags in the tone of a meme. A vision model checks that the picture is actually the game. The default aim is about five clips of 30–45 seconds for each hour of video.
- 📱 **Renders 9:16.** Webcam on top when the video has one, gameplay underneath, or a blurred background. Word-by-word subtitles, the hook, a credit for the streamer, and loudness at −14 LUFS. NVENC is used when the GPU can take it.
- ✅ **Leaves the last word with you.** Every clip waits in review. You can undo, jump to the next one, and read the post exactly as it would go out. Posting can be paused, and a failed post can be tried again.
- 🖥️ **A studio for the daily work.** Light and dark themes, a command palette (Ctrl/Cmd+K) that jumps to a page or scans a link you paste, and review keys (A approve, R reject, J/K/L to move through the clip, N for the next one). The library can be stills or a table. There is a first-run wizard, a health page with fixes for your OS, jobs with live progress and logs, and pages for streamers, accounts, and settings you can change while it runs.
- 💾 **Looks after the disk.** The data folder has a limit, 50 GB unless you change it. When it fills up, the oldest finished clips give their files back. Clips still waiting for you are left in place.
- 🎥 **Live recording, off unless you turn it on.** With `live.enabled`, a livestream can be recorded into a ring buffer and cut from chat bursts as they happen.
- 📤 **Posting, still experimental.** TikTok through a browser you have signed into, or through the official API. Out of the box it only writes files to a folder.

## Screenshots

| | |
|---|---|
| ![Dashboard: what needs you today, the latest clips and running jobs](docs/images/dashboard.png) | ![A clip under review: the video, the AI's reasons and the post exactly as it will go out](docs/images/clip-review.png) |
| ![Clips: everything ViceCut made, by status, as stills](docs/images/clips.png) | ![The clip library as a table: hook, channel, score, length, date](docs/images/clips-table.png) |
| ![The command palette: jump to a page or scan a pasted YouTube link](docs/images/palette.png) | ![Every keyboard shortcut, opened with ?](docs/images/shortcuts.png) |
| ![Discover: this week's GTA VI videos as one list, sorted by how fast they are watched](docs/images/discover.png) | ![A scan on the Jobs page, stage by stage](docs/images/jobs.png) |
| ![Publishing: the queue, with retry and a pause switch](docs/images/publishing.png) | ![Settings > Storage: the data folder against its limit](docs/images/storage.png) |
| ![The light theme: the dashboard](docs/images/dashboard-light.png) | ![The light theme: a clip under review](docs/images/clip-review-light.png) |
| ![On a phone: the dashboard with More open, and a clip under review](docs/images/phone.png) | ![The setup wizard checks your system and suggests fixes](docs/images/wizard-system.png) |

## Quick start

### Docker (3 commands)

```bash
git clone https://github.com/khangbuiquoc203/vicecut.git && cd vicecut
cp .env.example .env            # then open .env and set VICECUT_PASSWORD to something long
docker compose up -d            # Studio is at http://127.0.0.1:8080
```

Open <http://127.0.0.1:8080>, sign in with that password, and follow the wizard. It checks the machine, downloads the models with a progress bar, and finishes with a test clip. Compose also starts an Ollama container. For an NVIDIA GPU, uncomment the `deploy` block in `docker-compose.yml`. Your files live in `./workspace`.

A ready-made image is published for amd64 and arm64: `docker pull ghcr.io/khangbuiquoc203/vicecut:0.1` (or `:latest`). To use it, set `image: ghcr.io/khangbuiquoc203/vicecut:0.1` on the `vicecut` service in `docker-compose.yml` and remove the `build` line.

### Try it without installing anything real

```bash
pip install -e ./python
vicecut serve --demo           # http://127.0.0.1:8080, simulated data, calls no real service
```

`vicecut serve --demo --first-run` behaves like a fresh install, so you can walk the wizard.

### On your own machine

You need Python 3.12 or newer, ffmpeg 6 or newer (with libass and libx264), and [deno](https://deno.com), which yt-dlp uses for YouTube. Node.js 20 or newer is only needed to build the UI. [Ollama](https://ollama.com) is worth having, and so is a font that can draw Vietnamese diacritics.

```bash
git clone https://github.com/khangbuiquoc203/vicecut.git && cd vicecut
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ./python
cd web && npm ci && npm run build && cd ..               # build the web UI once
vicecut serve                                           # → http://127.0.0.1:8080
```

A wheel that already contains the UI (no Node.js required) comes from `python python/scripts/build_release.py` or from the [GitHub Release](https://github.com/khangbuiquoc203/vicecut/releases/latest). After that, the wizard takes over. The long version is in [docs/getting-started.md](docs/getting-started.md).

### With pipx (no Node.js, no clone)

```bash
pipx install vicecut                                   # from PyPI, web UI included
vicecut serve
```

pipx installs ViceCut and nothing else. ffmpeg, deno, and Ollama still come from your system. The wizard tells you what is missing and how to get it.

**Windows with an NVIDIA GPU:** `uv pip install -e "./python[gpu]"` adds the cuBLAS and cuDNN libraries Whisper needs. Then `winget install Gyan.FFmpeg`, `winget install DenoLand.Deno`, and `winget install Ollama.Ollama`. In a terminal, `. .\python\scripts\env.ps1` sets the rest up.

## What hardware do I need?

The wizard looks at the machine and suggests models. This is the table it uses.

| Your machine | Speech model | AI model (Ollama) | Notes |
|---|---|---|---|
| CPU, under 8 GB RAM | `base` (int8) | `qwen2.5:3b-instruct` | Slow; record at most 2 streams |
| CPU, 8–16 GB RAM | `small` (int8) | `qwen2.5:7b-instruct` | The default |
| CPU, over 16 GB RAM | `small` | `qwen2.5:7b-instruct` | |
| NVIDIA GPU, 6–12 GB VRAM | `medium` (float16, CUDA) | `qwen2.5:7b-instruct` | |
| NVIDIA GPU, 12 GB+ VRAM | `large-v3` (float16, CUDA) | `qwen2.5:14b-instruct` | Best quality |
| No Ollama | any | none: ranked by chat activity | Works, with weaker picks |

Videos with no chat replay are also transcribed in full with `large-v3-turbo` (`moments.speech_model`). The picture check uses a vision model (`ai.vision_model`, `gemma3:12b` unless you clear it). On an RTX 4060 Ti with 16 GB, running `qwen2.5:14b-instruct`, a 55-minute upload produced 5 clips in 9.5 minutes. A smaller model finishes sooner, and the picks and hooks get a bit rougher.

Plan on about 20 GB of free disk for images, models, and recordings. The Docker image itself is about 3.6 GB.

## Configuration

Nearly every knob lives in **Settings** in the web UI. Values are stored in the database and, where they can be, applied while the engine is running. [docs/configuration.md](docs/configuration.md) lists each one with its default and its limits. That page is generated from the code. `config.toml` is read once, on the first run. Secrets (API keys, tokens, and optional YouTube cookies) can be written in the UI and are never shown back. They can also come from environment variables (`.env.example`).

## Password protection

Studio binds to `127.0.0.1`. If you want it reachable from another machine (Docker does), set a password first. Without one, the server will not start:

```bash
vicecut set-password            # or set VICECUT_PASSWORD, or Settings > System in the UI
vicecut serve --host 0.0.0.0
```

If it is reachable beyond a network you trust, put a reverse proxy with TLS in front of it. See [SECURITY.md](SECURITY.md).

## FAQ

**YouTube says "Sign in to confirm you're not a bot".** ViceCut will not try to get around that. Wait and try again, update yt-dlp (`pip install -U yt-dlp`), or give it the cookies of **your own** account under **Settings > Live** (a `cookies.txt` file, or a browser name). Those cookies are your YouTube session. Keep them to yourself. More detail is in [docs/troubleshooting.md](docs/troubleshooting.md).

**Do I need a GPU?** You can run without one. Transcription is much faster with a GPU. On a CPU, stay with the `small` or `base` speech model and record fewer streams at once.

**Does it work on Windows and macOS?** Yes. CI runs the tests on Windows, macOS, and Linux, on Python 3.12 and 3.13. On Windows you still need ffmpeg, deno, and Ollama (the three `winget` commands above). Docker works anywhere Docker works.

**Is anything posted automatically?** Only if you turn posting on. The default writes clips and captions to `data/dry-run/`. Posting itself is experimental, and the next section is about that.

**Where is my data?** In `data/`. With Docker, that is `./workspace/data`: the database, clips, recordings, the secrets vault, and browser profiles. Nothing is sent home. ViceCut has no telemetry.

**Port 8080 is taken.** `vicecut serve --port 8081`, or change the published port in `docker-compose.yml`.

## Posting to TikTok (experimental)

Both ways of posting are experimental. The maintainers have not verified them against the live site, and both are off by default.

- **Browser.** `vicecut tiktok-login main` opens a real browser window. You sign in yourself. The session stays in `data/browser-profiles/main/`. If TikTok changes the page, the selectors to edit are under `[tiktok_browser] selectors` in `config.toml`.
- **Official API.** Create an app on developers.tiktok.com with Login Kit and the Content Posting API. Add the redirect URI `http://localhost:8765/callback`, put the client key and secret in Settings > Publishing (or in `.env`), then run `vicecut tiktok-auth main`. An app that has not passed TikTok's audit can only post privately.

Driving a browser may break TikTok's terms, and the account can be restricted. ViceCut does not fake a browser fingerprint and does not bypass captchas. Keep the volume low. The defaults are 6 posts a day, 90 minutes apart.

## Command line

The same work runs without the studio: `vicecut run` (find, scan, cut, score, render, queue, post), `vicecut scan-vod <url>`, `vicecut queue`, `vicecut approve <id>`, `vicecut rehook <clip>`, and `vicecut status`. `vicecut --help` lists the rest.

## Development

```bash
(cd python && ruff check . && ruff format --check . && mypy && lint-imports && pytest)
(cd rust && cargo fmt --all --check && cargo clippy --workspace --all-targets && cargo test --workspace)
cd web && npm run typecheck && npm run lint && npm run depcruise && npm run test:coverage && npm run build
cd web && npm run build-storybook && npm run test:e2e
```

Start with [CONTRIBUTING.md](CONTRIBUTING.md), [docs/development.md](docs/development.md), [docs/architecture.md](docs/architecture.md), and the [ADRs](docs/adr/).

## Known limits

- The YouTube and TikTok pieces (yt-dlp, chat-downloader, Playwright, the TikTok API) are tested in CI against simulated data. Scanning finished videos was also tried by hand on real Vietnamese GTA 6 videos before 0.1.0. TikTok posting was not.
- Age-restricted videos, and videos YouTube holds behind a bot check, can only be scanned with your own cookies.
- YouTube's HLS links expire after a few hours. The recorder asks for a fresh one, but a very long stream can still end up with gaps.
- Facebook Gaming, TikTok Live, and Twitch are not supported. A new platform means adapters for the `LiveFinder`, `LiveChatSource`, and `Recorder` ports.
- Help text in Settings is English only. The web UI has no Vietnamese translation yet.

## Disclaimer

ViceCut is published as source code, for learning and for anyone who wants to read it or run it themselves. The maintainer does not run it on other people's videos and does not publish clips. The MIT licence covers the code. It does not give anyone the right to cut or repost a stream. If you run the program, copyright and the platforms' terms are yours to handle. Posting to TikTok through an automated browser may break TikTok's terms and can get an account restricted. ViceCut does not bypass captchas, bot checks, or browser fingerprints, and a change that adds any of that will not be accepted. It is not affiliated with Rockstar Games, YouTube, Google, TikTok, or ByteDance. The full text is in [DISCLAIMER.md](DISCLAIMER.md).

## License

The source in this repository is [MIT](LICENSE). Grand Theft Auto, YouTube, and TikTok are trademarks of their owners. The details, and the licences of the libraries ViceCut is built on, are in [NOTICE.md](NOTICE.md).
