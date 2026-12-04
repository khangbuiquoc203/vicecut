# PyAV and ffmpeg/ffprobe

Researched 2026-12-04. Installed: av 15.1.0 (pyproject pins `>=15,<16`).

## 1. How ViceCut uses it today

**PyAV is not imported by ViceCut.** It is a transitive need of faster-whisper, pinned because
faster-whisper 1.2.x passes `metadata_errors=` (pyproject.toml comment). faster-whisper decodes the
input to 16 kHz mono float32 with `av.open(..., metadata_errors="ignore")` and
`av.audio.resampler.AudioResampler` (`faster_whisper/audio.py:37-63`). It goes away with
faster-whisper (see `faster-whisper.md`): a native port decodes with ffmpeg instead.

**ffmpeg/ffprobe binaries via subprocess** are the real media engine. Rules in
adapters/media/ffmpeg.py:1-4: argument lists only, absolute paths (`shutil.which`, :40-44, looked up
on first use :63-68), timeouts on every call.

- `FfmpegRunner.run(args, cwd, expected_s)` (ffmpeg.py:70-84): `ffmpeg -hide_banner -loglevel error
  -nostdin -y ...`, timeout 900 s, stderr tail (800 chars) in `RenderError`.
- With `expected_s`, `_run_reporting` (:94-131) adds `-progress pipe:1 -nostats`, parses
  `out_time`/`speed` (FfmpegProgressParser, ffmpeg_progress.py) into the ambient progress sink;
  a `threading.Timer` kills at timeout; stderr to a temp file.
- `capture(args, timeout_s=1800)` (:86-92): stdout of measuring filters.
- `spawn(args, log_file)` (:133-136): long-running recorder; stderr to a log file.
- `probe(path)` (:138-170): `ffprobe -v error -print_format json -show_streams -show_format`;
  reads `codec_type, width, height, format.duration | stream.duration`, `has_audio`.
- Process control (media/process.py): own process group (`CREATE_NEW_PROCESS_GROUP` /
  `start_new_session`, :85-89), tree kill (`taskkill /PID n /T /F` on Windows, `killpg` SIGTERM or
  SIGKILL elsewhere, :22-46), `run_capturing` that kills the tree on timeout (:92-115). Reason:
  Chocolatey's `ffmpeg` shim orphaned the real ffmpeg.

Command lines (all to keep byte-identical):
- Render (renderer.py:115-154): `-i SRC -t D -filter_complex GRAPH -map [vout] <encoder> -pix_fmt
  yuv420p -r OUT_FPS` + audio `-map 0:a:0 -af loudnorm=I=<lufs>:TP=-1.5:LRA=11 -c:a aac -b:a 128k
  -ar 44100` or `-an`, `-movflags +faststart OUT`; captions via `ass=captions.ass[:fontsdir=..]`
  (renderer.py:104-113, needs libass); filtergraphs in layouts.py.
- Encoders (encoders.py:27-45): `libx264 -preset P -crf N`; `h264_nvenc -preset p5 -rc vbr -cq N+6
  -b:v 0`; NVENC probe `-f lavfi -i color=c=black:s=1080x1920:d=0.2:r=30 -c:v h264_nvenc -f null -`.
- Cut (cutter.py:29-35), DASH local cut (youtube/dash_sections.py:147-154): `-ss -i -t` re-encode,
  `aac 160k`.
- Loudness (loudness.py:26-28, 66): `-af aresample=8000,asetnsamples=n=8000:p=0,astats=metadata=1:
  reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-`, parsed with a regex (:30).
- Thumbnails (thumbnails.py:30-31), preview frame (preview.py:57), Demucs WAV decode (vocals.py:47).
- Live recorder (youtube/recorder_runs.py:160-181): `-reconnect 1 -reconnect_streamed 1
  -reconnect_delay_max 5 -i URL [-i URL2] -map ... -c copy -f segment -segment_time ...
  -segment_list ... -reset_timestamps 1`.
- yt-dlp also runs ffmpeg itself (`external_downloader_args`, vod_footage.py:189).
- Health (health/system.py:34-68): `ffmpeg -version`, `-filters` (must have `subtitles`),
  `-encoders` (must have `libx264`), version 6+; GPU via `nvidia-smi` (health/hardware.py:30).

## 2. Rust options

| Option | Version / date | Licence | Notes |
|---|---|---|---|
| `std::process` / `tokio::process` | std | n/a | what CLAUDE.md asks for; full control of groups and kill |
| `ffmpeg-sidecar` | 2.7.1, 2026-11-27 | MIT | wraps the ffmpeg CLI; iterator over stderr progress and rawvideo frames; returns a plain `std::process::Child`; optional `auto_download()` (must never be called: unallowlisted network) |
| `ffmpeg-next` (zmwangx/rust-ffmpeg) | 9.1.0, 2026-11-11 | WTFPL | libav* bindings, FFmpeg 3.4-8.0; README: "currently in maintenance mode"; needs FFmpeg dev libraries per target (and GPL-licensed builds for libx264) |

ffmpeg-next would replace a stable CLI contract with an FFI one, relink libass/libx264/NVENC per
target, and change nothing the user sees. ffmpeg-sidecar adds little over our own 150 lines and
does not do process groups or tree kill.

## 3. Recommendation

Keep the **ffmpeg/ffprobe subprocess** design. Port `ffmpeg.py`, `process.py`, `ffmpeg_progress.py`
and `progress_tail.py` to `tokio::process::Command` (argument vectors, `kill_on_drop`, process group
via `CommandExt::process_group(0)` on Unix and `CREATE_NEW_PROCESS_GROUP` creation flag on Windows,
`taskkill /T /F` for tree kill, `tokio::time::timeout`). Use `serde_json` for ffprobe output. For
audio needed by a native Whisper later: `ffmpeg -i IN -vn -ac 1 -ar 16000 -f f32le pipe:1`.

Parity risk: **low**. The same binary receives the same arguments, so output files are identical.
Differences to watch: float formatting in arguments (`f"{x:.3f}"` must become `format!("{x:.3}")`,
and plain `str(float)` such as `-ss str(STILL_AT_S)` must reproduce Python's repr), stderr tail
truncation by characters vs bytes, progress parsing. Detection: record every ffmpeg/ffprobe command
line the Python app runs (wrap `FfmpegRunner` in a recording fake in the record step) and assert the
Rust argument vectors are equal string by string; for a few renders compare output with
`ffmpeg -f framemd5` (deterministic for libx264 with the same build, not for NVENC).

Fallback: none needed; ffmpeg-sidecar for frame iteration if hand-written rawvideo reading proves
tedious.

Open question: none blocking. (Minor: keep resolving `ffmpeg` from PATH lazily so Studio starts
without it, as today.)
