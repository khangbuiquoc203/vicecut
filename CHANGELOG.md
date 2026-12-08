# Changelog

All notable changes to ViceCut. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- **`vicecut serve --demo --replayable`**: the demo with a stopped clock, counting IDs and jobs that
  finish before their request returns, so it answers the same way on every start and on any machine.
  The Rust port records the API against it.

### Changed

- **Python and Rust side by side.** The repository now has three folders at the top: `python/` (the Python
  backend, its tests and maintainer scripts), `rust/` (the Rust backend) and `web/` (Studio, served by both).
  Neither backend replaces the other; both get every feature and both will be released
  ([ADR 0017](docs/adr/0017-python-and-rust-side-by-side.md)). From a checkout, install with
  `pip install -e ./python` and run the Python checks from `python/`. The PyPI package and the
  `vicecut` command do not change.

### Security

- **Redirects stay inside the allowlist.** The HTTP client followed a redirect to any host, so a server on
  the allowlist could send a request (with its body) somewhere else. Every redirect is now checked against
  the allowlist like the first request ([ADR 0016](docs/adr/0016-redirects-inside-the-allowlist.md)).

## [0.1.1] - 2026-12-04

A maintenance release: no change to how clips are found, made or posted.

### Added

- **`vicecut --version`** prints the installed version (handy in bug reports).

### Fixed

- **A cleaner source package.** The 0.1.0 source archive on PyPI carried a test cache committed by
  mistake (compiled test files, no secrets). It is gone from the repository, `node_modules/` is ignored
  anywhere, and the source archive now excludes tool caches.
- **No personal email in the package metadata.** Security reports and code-of-conduct reports go
  through GitHub's private vulnerability reporting (Security tab).

### Security

- **Development dependencies with known vulnerabilities removed** (19 Dependabot alerts, none in what
  ViceCut ships). The licence check reads `web/package-lock.json` instead of running
  `license-checker-rseidelsohn`, and Storybook's docgen plugin is pinned to a release without
  `glob`/`minimatch`. `npm audit` reports nothing.
- **Error messages stay in the server log where they could leak** (found by CodeQL). Before sign-in,
  the API answers with fixed text per kind of failure ("Sign in to continue.", a missing security
  token, too many attempts) instead of the error's own message. For a signed-in user, an unexpected
  error (500) says that something went wrong and points to the log; errors from an outside service
  (502) still say which service failed.
- **Supply-chain checks.** Every GitHub Action is pinned to a commit and the Docker base images to a
  digest, CodeQL scans the Python and TypeScript code, and OpenSSF Scorecard rates the repository
  (badge in the README).

### Changed

- **README:** install with `pipx install vicecut`, the ready-made Docker image
  (`ghcr.io/khangbuiquoc203/vicecut:0.1`), PyPI, release and Scorecard badges, and a new social
  preview made by `scripts/make_social_preview.py`.

## [0.1.0] - 2026-12-03

First public release: **ViceCut**, clips of Vietnamese GTA 6 (GTA VI) streamers and YouTubers, and
**ViceCut Studio**, its web UI. The command is `vicecut`.

### Added

- **Past videos, each scanned once.** The finished live streams and uploads of the followed channels
  are found and scanned without asking (`videos.scan_followed`). The **Discover** page searches YouTube
  for this week's Vietnamese GTA 6 videos (Scan, Dismiss, Search now), with an optional autopilot
  (`videos.auto_scan`, `auto_scan_per_day`). A video scanned to the end is recorded and never scanned
  again. A scan aims for `videos.clips_per_hour` (5) clips of 30-45 s per hour of video, at most 40
  (ADR 0008, ADR 0011).
- **Moments from several signals (ADR 0007, ADR 0012).** Chat replay, timestamps in comments, "Most
  replayed", loudness and, for videos without a chat, the streamer's speech: the whole video is
  transcribed with a fast model and a local AI reads it four minutes at a time. Only the chosen regions
  are downloaded (at 480p, from the DASH fragment index), the kept clips again in 1080p. Statistics
  per source at `GET /api/v1/stats/moment-sources`.
- **AI that writes for fast scrollers (ADR 0010).** The judge scores reactions, fails, chaos and
  quotable lines high. An AI trims each clip to the moment. Hooks and captions use a Vietnamese meme
  voice; hooks with chat codes or one word repeated are rejected, a quote shows in quotation marks.
- **The picture check (ADR 0009).** A vision model (`ai.vision_model`, default `gemma3:12b`) looks at
  four frames of each clip: a clip of another game is dropped, and how much happens on screen counts
  for 40 % when the clips are chosen. The webcam panel appears only when the video has a webcam box.
- **Fast scans (ADR 0013).** Several AI requests at once (`ai.llm_parallel`, 4: 2.3 times the
  throughput), regions analysed while the others download, the regions cut from the whole-video
  speech instead of transcribed again, two encodes at once, NVENC when the driver allows it, the full
  transcription (second model, voice isolation, AI review) only for kept clips. One scan runs at a
  time; every scan logs its time per step.
- **Jobs with live progress (ADR 0006).** Weighted stages, a sentence, progress bar, MB and speed,
  ETA, per-region rows and a log; the Jobs page has a detail panel with Cancel.
- **Studio web UI** (`vicecut serve`, English): Dashboard, Discover (sort, filter, followed channels),
  Jobs (named after the video, clip jobs apart from searches and checks), Clips (a grid of small
  stills, `GET /clips/{id}/versions/1/thumbnail`; review, edit caption and hashtags, approve, reject,
  rewrite hook), Publishing, Streamers, TikTok accounts, Live and Settings.
- **First-run setup wizard** and **system health**: ffmpeg, fonts, disk, Ollama and model, speech
  model, GPU libraries, YouTube access, deno, Chromium and GPU checks with fixes per platform;
  hardware-based model recommendation; model downloads with progress; a test scan.
- **Settings in the database** with validation, presets, history and revert, optimistic locking, and
  hot-apply. `docs/configuration.md` is generated from the schema.
- **Encrypted, write-only secrets** and **optional user-supplied YouTube cookies** for yt-dlp (a
  cookies file or a browser name, off by default, never logged or returned by the API).
- **Password protection:** `vicecut set-password` / `VICECUT_PASSWORD`, scrypt, session cookie, CSRF
  token, sign-in rate limit; listening beyond localhost requires a password.
- **Live recording (off by default, `live.enabled`):** live streams recorded into a ring buffer and cut
  from chat bursts as they happen. Programs run in their own process group and are stopped as a tree,
  so no ffmpeg is left behind (Chocolatey's shim on Windows).
- **Demo mode** (`vicecut serve --demo`, `--first-run`) with simulated data, used by the end-to-end
  tests.
- **Quality gates:** Python tests with import-linter architecture checks, Vitest with coverage
  thresholds, Playwright end-to-end tests with axe accessibility checks (light and dark), Storybook,
  contract check between the OpenAPI file and the generated TypeScript types, gitleaks, pip-audit, npm
  audit, licence policy check.
- **Packaging:** web UI embedded in the wheel and in the Docker image (multi-stage build, non-root,
  health check, deno included), docker-compose with an Ollama service, release workflow for PyPI and
  GHCR.
- Legal and community files: MIT licence, `NOTICE.md`, `THIRD_PARTY_NOTICES.md`, `DISCLAIMER.md`,
  `SECURITY.md`, `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`.
- **Pause posting.** A switch on the Publishing page (and `publishing.paused` under Settings >
  Publishing) holds every post back; approved clips wait in the queue and go out in order on resume.
- **Storage limit.** Settings > Storage sets how much disk the data folder may use (`storage.max_gb`,
  50 GB) and how long finished clips keep their files (`storage.keep_days`, 30 days). Over the limit,
  the oldest published or rejected clips lose their files first (clips waiting for review or posting
  are never touched); footage a cut-short scan left behind goes after a day. If that is not enough,
  new scans wait with a clear message. The panel shows what fills the folder and has "Clean up now".
- Retry a failed post and release a held one from the Publishing page; undo a rejection; "Next clip"
  and "Will be posted as" on the clip page; a link to the source moment on YouTube; a Hidden list on
  Discover to restore dismissed videos and channels put aside; older jobs on the Jobs page.
- **Videos behind a YouTube sign-in are set aside.** When a scan fails because YouTube asks for a
  signed-in session (age restriction, bot check), the video is no longer scanned again on its own (the
  autopilot and the retry of unfinished scans skip it). It is listed under Discover > Hidden, where it
  can be restored once your own cookies are added in Settings > Live.
- **Calmer Studio screens.** The dashboard opens with what needs you, then running jobs and the latest
  clips; the totals sit in one quiet row at the bottom instead of six boxes at the top. Status labels
  lost their decorative dot, a clip card no longer repeats the status of the tab it is listed under,
  and settings only label the fields whose change waits for something (a restart, the next live
  session). The tag field shows a focus ring for keyboard users.

- **A new look on Radix Themes (ADR 0014).** Studio uses Radix's own colours, unchanged: amber,
  the sun of the logo, as the accent with sand greys, and the logo's sunset (amber, orange, crimson)
  on progress bars. Text is set in Be Vietnam Pro, the font of the clips' subtitles, instead of Inter.
  Dark mode is the main theme and both themes meet WCAG AA. Buttons, cards, alerts, badges, dialogs,
  tabs, selects, switches and text fields are Radix components.
- **A quicker app shell.** The sidebar groups the daily pages apart from the setup pages; on a phone
  the bottom bar keeps four pages and puts the rest under More. Ctrl/Cmd+K opens a command palette
  that jumps to any page and scans a pasted YouTube link straight away; `?` lists every shortcut and
  `g` then a letter changes page. A theme menu picks dark (the default), light or the system's
  setting, and each page names itself in the browser tab.
- **Faster review.** The clip page keeps the video in view while you read and edit; J, K and L move
  through it, N opens the next clip, and the Approve and Reject buttons show their keys. The AI's
  reasons sit in one list (reason, chat score, source). The clip library switches between stills
  and a table (hook, channel, score, length, date), kept in the URL.
- **Calmer lists and clear dead ends.** Discover lists this week's videos as rows in one panel, with
  Scan and Follow as quiet buttons instead of an orange one on every card; Publishing uses the same
  table as the clip library. A page that breaks shows what went wrong with Reload and the way back,
  inside the app, and an unknown address shows the logo and the way home.
- Dashboard to-dos are whole-row links. Screenshots of eight main screens are compared with recorded
  ones (`npm run test:visual`), so a change that breaks a layout is caught; the README images show the
  new look.
- **Demo clips that look like ViceCut's output.** Demo mode no longer shows ffmpeg test patterns: each
  clip is an invented sunset scene in the logo's colours (a banded retro sun, a lit skyline, a passing
  car) with the hook on top, Vietnamese subtitles with the shouted word in yellow and the streamer
  credit, drawn by ffmpeg in Be Vietnam Pro. No game footage or stream is used. Demo clips also carry
  the reasons the AI would give instead of "Sample data".

### Notes

- Posting to TikTok (browser and official API modes) is **experimental and not verified by the maintainers**;
  the default is a dry run that only writes files.
- yt-dlp 2026.11.23 or newer is required: older releases fail YouTube's JavaScript challenge and
  downloads crawl.
- ViceCut has no captcha, bot-check or fingerprint evasion and will not accept any.
