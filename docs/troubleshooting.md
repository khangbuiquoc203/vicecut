# Troubleshooting

Start with **Settings > System > System health**: it checks everything below and tells you how to fix each
item on your operating system. Logs are printed by `vicecut serve` (and by `docker compose logs vicecut`).

## "Sign in to confirm you're not a bot" (YouTube)

YouTube sometimes refuses automated requests. ViceCut has no workaround and never will. Options:

- Wait and retry; it is often temporary or tied to your network.
- Give yt-dlp the cookies of your own YouTube account: **Settings > Live > YouTube cookies**, either a
  `cookies.txt` file in Netscape format (export it with a browser extension you trust) or the name of a
  browser (`chrome`, `firefox`, `edge`) to read cookies from. They are stored encrypted, never shown again, and
  never logged. They give access to your YouTube session: use your own account, never share the file.
- Update yt-dlp: `pip install -U yt-dlp` (YouTube changes often).

## "Requested format is not available"

Update yt-dlp first. ViceCut picks the stream from the formats yt-dlp reports; if none has both video and
audio, the message lists what was available. Please open an issue with that line.

## ffmpeg problems

The check needs ffmpeg 6+ with `libass` (subtitles) and `libx264`. Windows: `winget install Gyan.FFmpeg`.
macOS: `brew install ffmpeg`. Debian/Ubuntu: `sudo apt install ffmpeg`. Open a new terminal afterwards so
`PATH` updates.

## Many ffmpeg processes keep running after the engine stopped

Seen on development builds before the first release, when `ffmpeg` on your PATH is a launcher (for
example Chocolatey's shim on Windows): stopping a recording ended the launcher but not the real ffmpeg
behind it, which kept writing to `data/recordings`. Update, then end the leftovers once: on Windows
`Get-CimInstance Win32_Process -Filter "Name='ffmpeg.exe'"` lists them (the recorders have `googlevideo`
and `-reconnect` in their command line); on Linux or macOS `pkill -f -- '-reconnect_streamed'`. The
recording folders are not removed for you: use **Settings > System > storage cleanup**.

## No subtitles or square boxes instead of Vietnamese letters

The font is missing. Put Be Vietnam Pro (OFL, in `assets/fonts/`) or Noto Sans in the fonts folder and set
`fonts_dir` in `config.toml`, or install `fonts-noto-core` on Linux. The Docker image already has Noto.

## Ollama

- *Not reachable*: start Ollama (`ollama serve`) and check `Settings > AI > Model server address`. In Docker
  the address is `http://ollama:11434/v1`.
- *Model not pulled*: `ollama pull <model>` or use the setup wizard's download button.
- No Ollama at all: set the judge to *Chat score only*; clips are ranked by chat activity.

## It is slow

Transcription dominates. On an NVIDIA GPU install `pip install -e "./python[gpu]"` and set Whisper to `cuda` /
`float16` (the wizard recommends this). On CPU use a smaller Whisper model (`small` or `base`) and lower
**Settings > Live > Streams recorded at once**.

## Downloads from YouTube crawl although my connection is fast

yt-dlp has to solve a small JavaScript challenge before YouTube hands out full-speed links. If it
cannot, the links are throttled. ViceCut writes "yt-dlp could not solve YouTube's JavaScript
challenge" in the job log when that happens. Fix: `pip install -U yt-dlp` (releases before 2026.11.23
failed on the current player; ViceCut now requires that version) and make sure `deno` is installed
and on the PATH (`deno --version`).

## Rendering does not use the GPU (NVENC)

ViceCut tries one tiny NVENC encode at start and renders with x264 when it fails. The usual reason is an
old NVIDIA driver: run `ffmpeg -hide_banner -f lavfi -i color=s=256x256:d=0.1 -c:v h264_nvenc -f null -`;
"Driver does not support the required nvenc API version" means the ffmpeg build is newer than the
driver (ffmpeg 9 needs 610 or newer). Either update the driver, or put an ffmpeg build that matches it
(for example an ffmpeg 8.0 build, which needs 570 or newer) in a folder of its own and set
`[app] ffmpeg_dir` in `config.toml` (or `VICECUT_FFMPEG_DIR`) to that folder, then restart ViceCut.

Decoding stays on the CPU on purpose: with the crop, scale and caption filters on the CPU, GPU decoding
(NVDEC) was measured slower, not faster.

## Transcription fails with "cublas64_12.dll is not found"

The GPU speech model needs NVIDIA's cuBLAS and cuDNN libraries, installed by `pip install "vicecut[gpu]"`.
On Windows ViceCut finds them in its Python environment by itself; System health shows the check
"GPU libraries for the speech model". When they are missing, the scan stops with this error (the speech
model hangs if it is tried again in the same process, so ViceCut does not retry it): install the extra,
or set the speech device to CPU in Settings, then restart ViceCut.

## Port 8080 is in use

`vicecut serve --port 8081` (or change the published port in `docker-compose.yml`).

## "refusing to listen on 0.0.0.0 without a password"

By design. Run `vicecut set-password` or set `VICECUT_PASSWORD`, then start again.

## I forgot the Studio password

With shell access: `vicecut set-password` sets a new one (unless `VICECUT_PASSWORD` is set in the
environment, which wins). Or delete `data/auth.json` while Studio is stopped to remove the password
(only do that if Studio listens on localhost).

## Posting to TikTok does not work

Posting is experimental and not verified by the maintainers; see [DISCLAIMER.md](../DISCLAIMER.md). The
default is a dry run that only writes files. If you switch it on: the browser mode needs Chromium
(`playwright install chromium`) and a one-time `vicecut tiktok-login <account>` on a machine with a screen;
the official API needs a TikTok developer app and `vicecut tiktok-auth <account>`.

## Starting over

Stop ViceCut and delete the `data/` folder (database, clips, recordings, browser profiles, secrets) to
reset everything, or just `data/vicecut.db` to forget channels, clips and settings but keep files.
`config.toml` is imported again on the next start.

## Still stuck?

Open an issue with the output of **System health** (it contains no secrets) and the relevant log lines. Remove
anything private first.
