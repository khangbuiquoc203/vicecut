# yt-dlp and yt-dlp-ejs

Researched 2026-12-04. Installed: yt-dlp 2026.11.23, yt-dlp-ejs 0.8.0 (pyproject pins `>=2026.11.23`
and `>=0.8`; deno must be on PATH, checked by adapters/health/system.py:74-93).

## 1. How ViceCut uses it today

**Library API, not a subprocess.** Every call builds `yt_dlp.YoutubeDL(options)` in-process:

| Use | Where | Options / calls |
|---|---|---|
| Metadata (live check, resolve, search details) | youtube/ytdlp.py:31-42 | `quiet, skip_download, noprogress, logger=ChallengeWatch`; `extract_info(url, download=False)` |
| Live finder | ytdlp.py:64-78 | `/channel/<id>/live` or `/@handle/live`; "not live" detected from error text (:27, :74) |
| Live search | ytdlp.py:109-116 | `results?search_query=..&sp=EgJAAQ%253D%253D`, `extract_flat="in_playlist"`, `playlistend=N` |
| Weekly video search, channel tabs | youtube/video_search.py:33-48 | same flat extraction; `sp=CAISBAgDEAE%253D`; tabs `streams`, `videos` |
| Fields read | ytdlp.py:45-61, video_search.py:55-104 | `id, channel_id, uploader_id, channel, uploader, title, live_status, is_live, concurrent_view_count, duration, view_count, release_timestamp, timestamp, upload_date, heatmap (inspector.py:52), formats[]` |
| HLS URLs for the live recorder | ytdlp.py:147-190 | `format="best", ignore_no_formats_error=True`; picks formats itself by `vcodec/acodec/height/protocol/abr` |
| VOD section download | youtube/vod_footage.py:165-190 | `extract_info(url, download=False, process=False)` cached, then `process_ie_result(deepcopy(info), download=True)` with `format=vod_format(h)` (:43-45), `outtmpl`, `download_ranges=download_range_func(None, [(start, end)])`, `force_keyframes_at_cuts`, `merge_output_format="mp4"`, `progress_hooks`, `external_downloader_args={"ffmpeg_o": ["-progress", file, "-nostats"]}` |
| DASH byte ranges (fast path) | vod_footage.py:132-163, 200-237; dash_sections.py | `format=dash_format(h)` (:193-197); `process_ie_result(..., download=False)["requested_formats"]`; then `ydl.dl(part, fmt_with_Range_header)` 4 workers in parallel |
| Audio track only | youtube/audio_track.py:17-39 | `format="bestaudio[abr<=64]/worstaudio/bestaudio"`, `outtmpl`, `progress_hooks`, `ydl.download([url])` |
| Chat replay | youtube/chat.py:97-125 | `skip_download, writesubtitles, subtitleslangs=["live_chat"], nopart=True, outtmpl, progress_hooks`; parses `<id>.live_chat.json` lines (chat.py:32-64) |
| Comments | youtube/comments.py:20-48 | `getcomments=True`, `extractor_args={"youtube": {"max_comments": [N,N,"0","0"], "comment_sort": ["top"]}}`, `no_warnings` |
| Cookies | youtube/cookies.py:27-45 | `cookiefile` or `cookiesfrombrowser=(browser,)`, from the SecretVault |
| Progress | youtube/progress.py:16-63 | hook fields `status, downloaded_bytes, total_bytes, total_bytes_estimate, speed, fragment_index, fragment_count` |
| JS challenge | youtube/challenge.py:13-49 | logger warnings containing "n challenge solving failed" / "error solving n challenge" |
| Errors | everywhere | `yt_dlp.utils.DownloadError` -> `ExternalServiceError`; sign-in wall -> `LoginRequiredError` (login.py:31-33) |

## 2. Rust options

- **No Rust reimplementation of YouTube extraction exists that tracks YouTube's changes the way
  yt-dlp does** (signature/"n" challenge via yt-dlp-ejs + deno, client rotation, PO tokens).
- `yt-dlp` crate (boul2gom/yt-dlp) 2.10.1, 2026-11-30: a wrapper that downloads and drives the
  yt-dlp binary. **Licence GPL-3.0-only**: incompatible with shipping ViceCut under MIT. Do not use.
- Upstream binaries (yt-dlp README "Release files"): `yt-dlp.exe` (Windows x64), `yt-dlp_macos`
  (universal), `yt-dlp_linux` (x86_64), `yt-dlp_linux_aarch64`, or the `yt-dlp` zipimport needing
  Python. All four ADR-007 targets covered. The README says official executables do not need
  `--remote-components` for EJS (inference: the EJS scripts are bundled); deno is still needed
  (`--js-runtimes`: "Only deno is enabled by default").
- yt-dlp README, "Embedding": programs "should avoid parsing the normal stdout" and
  `extract_info` output is not guaranteed JSON-serialisable; machine output is `-J`/`-j`,
  `--print`, `--progress-template`.

## 3. Recommendation: external `yt-dlp` subprocess

Run `yt-dlp` (absolute path from PATH or a configured path) with an argument list, a timeout and the
`process.py` tree kill, through one `YtDlpCli` adapter that maps each Python option set to flags:

| Python option | CLI flag |
|---|---|
| `extract_info(download=False)` | `-J --no-warnings` (stdout = one JSON document) |
| `extract_flat="in_playlist"`, `playlistend=N` | `--flat-playlist -I :N` (or `--playlist-end N`) |
| `cookiefile` / `cookiesfrombrowser` | `--cookies FILE` / `--cookies-from-browser NAME` |
| `ignore_no_formats_error` | `--ignore-no-formats-error` |
| `getcomments` + extractor args | `--write-comments --extractor-args "youtube:max_comments=N,N,0,0;comment_sort=top"` with `-J` |
| chat replay | `--skip-download --write-subs --sub-langs live_chat --no-part -o TEMPLATE` |
| audio | `-f "bestaudio[abr<=64]/worstaudio/bestaudio" -o TEMPLATE` |
| section | `-f FORMAT --download-sections "*START-END" --force-keyframes-at-cuts --merge-output-format mp4 --downloader-args "ffmpeg_o:-progress FILE -nostats"` |
| cached info + `process_ie_result` | `--load-info-json FILE` (write the `-J` output once) |
| `progress_hooks` | `--newline --progress --progress-template "download:%(progress)j"` parsed line by line on stdout |
| logger warnings | read stderr lines starting `WARNING:` for the challenge markers |

DASH fast path: take `requested_formats[].url` and `http_headers` from `-J -f <dash_format>` and fetch
byte ranges with the Rust HTTP client (4 parallel ranged GETs, `CHUNK_BYTES` 4 MiB), parse `sidx`
in Rust (dash_sections.py is pure Python already). Needs `.googlevideo.com` on a media-only allowlist.

Parity risk: **medium**. What can differ: `--load-info-json` reprocesses a processed info dict,
whereas Python passes an unprocessed one (`process=False`); format choice could differ. Error text
used for "not live" and sign-in detection must come from stderr (`ERROR: ...` prefix). Progress
figures equal only in shape. Our own range requests may be throttled unlike `ydl.dl` (the reason
the code goes through yt-dlp; measured 2026-11-26). Detection: record `-J` outputs and the
Python-chosen formats for a fixed set of videos and compare the selected `format_id`s; replay chat
files through both parsers; time a section download for throughput.

Fallback: if direct range fetches are slow, run `yt-dlp --load-info-json F -f ID
--downloader-args "http:..."` per range, or keep the ffmpeg section path (already the fallback).

Open questions: (1) ship/pin a yt-dlp binary in the Rust Docker image and Windows release, or
require it on PATH like ffmpeg? (2) Who updates it: yt-dlp must be current for YouTube to work.
