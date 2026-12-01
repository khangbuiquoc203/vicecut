# ADR 0007: Multi-signal moment sources for past videos

- Status: accepted
- Context: scanning a past video used the chat replay alone: it downloaded the whole chat (about 113 MB for
  a 100-minute stream), found bursts, and downloaded a 45-second window for each. That works only for
  finished live streams that have a chat replay, and it needs a long download before anything is known. The
  idea behind this change was to use YouTube's "Most replayed" curve (`heatmap` in yt-dlp's info) to pick
  regions first and download only those. The product also has to work on ordinary videos that have no chat.

## What was measured first (2026-11-22, yt-dlp 2026.10.26)

| Signal | Result |
|---|---|
| Heatmap ("Most replayed") | Absent for **11 of 11** finished Vietnamese live streams (17k to 3.9M views, 34 min to 9.7 h) and for 4 live streams; present (100 buckets, values 0-1) for 4 of 4 regular videos with 3.4M+ views; absent for 5 of 5 regular videos with 666k views or fewer. No error when absent: the key is simply missing. |
| Timestamps in comments | 9 Vietnamese GTA VI videos: 0 to 39 timestamped comments among the top 500; one video (the 1.17M-view stream VOD) has a clear cluster (39/500, the best 30 s bin weighs 16 against 5 for the next). **4 of 5 live VODs have comments turned off.** Fetching 500 comments takes 1.3 to 8.7 s. |
| Chapters | Present in 4 of 14 videos: a boundary hint only. |
| Audio loudness | Audio-only download of a 100-minute VOD: **45 MB in 5.8 s**; ffmpeg `astats` analysis: 12 s. Exists for every video. Quality not proven (one of three chat moments fell in a loud window). |

## Decision

- **Regions, then download, then AI.** Signals point at *regions*; only those are downloaded
  (`download_ranges`); the AI chooses the exact clip inside each region; the best clips are rendered. The
  whole video is never downloaded. The audio-only track (about 0.45 MB per minute) is, to measure loudness,
  and its size is shown in the job's progress and log.
- **Strategy + Composite.** `MomentSource` (`application/moment_sources.py`) has four implementations:
  chat replay, comment timestamps, heatmap, loudness. `CompositeMomentSource` runs the enabled ones cheapest
  first, tolerates a source that has no data or fails ("Comments disabled", "No 'Most replayed' data": noted in
  the job log and skipped), and turns the peaks into regions.
- **Pure domain logic** (`domain/`): `comment_signals` (parse and cluster timestamps), `heatmap`
  (`heatmap_peaks`), `loudness` (local baseline over about 5 minutes instead of the video mean; a peak must
  last 2 s; long steady passages, likely music, lose most of their score), `regions` (scoring and budgets),
  `clip_trim` (validate the AI's cut, default window, sentence boundaries).
- **Scoring.** Each source scores its own peaks 0-1 (half rank, half raw strength). A region's score is the
  weighted mean over the sources that had data, each weighted by its setting times its *evidence* (comments:
  linear up to 8 timestamped comments; chat: up to 200 messages). Defaults: chat 1.0, comments 0.8,
  heatmap 0.7, loudness 0.5; chapters carry no score. Not tuned on data yet.
- **Budgets.** At most `max_regions` (default: twice the clips asked for) regions go to the AI; regions two
  or more sources agree on go first; regions only loudness found are capped (default: the clips asked for).
  The first and last 2 % of the video are ignored (intros and outros are loud and replayed).
- **AI trim.** An LLM gets the region's timed transcript, the peak, chat and the length limits, and returns
  `clip_start_s`, `clip_end_s` (15-60 s). Pydantic validates the JSON; `resolve_trim` validates the times
  again (inside the region, long enough, short enough) and snaps them to sentence boundaries; any failure
  falls back to a window around the peak. Transcript and chat are untrusted data (the same containment as
  the judge). The clip is cut from the already downloaded region file with ffmpeg.
- **Two phases per scan.** Every region is downloaded, transcribed, trimmed and rated; only the best
  `max_clips` are rendered (the hook is written then). Regions that are not used keep their record and reason
  ("score 3: …", "not among the best 2 clips (AI score 7)").
- **Measuring the sources.** A region stores the score of every source that found it (`score.<source>` in
  `moments.signals`, no schema change). `GET /api/v1/stats/moment-sources` counts per source how many regions
  were proposed, passed the AI threshold, were approved and rejected by the user. Weights are *not* adjusted
  automatically: the data is for tuning by hand.
- **Short answers are stretched, not thrown away.** The local model often returns a cut below the minimum
  (3 to 14 s in the first real runs, 7 of 11 regions). A cut inside the region is kept: too short grows
  around its middle to the minimum, too long stops at the maximum. Only a cut outside the region, or with
  its end before its start, falls back to the window around the peak (the job log says so).
- **Footage of a region that does not become a clip is deleted** right after the verdict; a rendered
  clip keeps its source for re-hooking.
- **Sign-in walls.** An age-restricted or bot-checked video raises `LoginRequiredError` with the opt-in
  cookies hint (Settings > Live); with cookies configured yt-dlp already sends them. No other workaround.
- **Settings:** a new `moments` section (source switches, weights, comment count, loudness and heatmap
  thresholds, region shape, `ai_trim`, clip length limits), applied at the start of each scan.
- **Live engine unchanged.** During a live stream the chat spike plus ring buffer still decide; no heatmap
  exists yet. A post-live rescan was dropped: finished live streams have no heatmap even days later.

## Speed: what the first real runs showed and what changed

The first real scans (2026-11-24) saved bytes but not time (the VOD that took 10 minutes with the chat
alone took 19). Measured: section downloads at about 0.3 MB/s while an audio-only download of the same
video ran at 8-11 MB/s on the same connection, and the log of every scan held "n challenge solving
failed" (yt-dlp 2026.10.26 could not solve the player's JavaScript challenge, so YouTube throttles the
links). Changes, in order of how sure the cause is:

- **yt-dlp 2026.11.23** solves the challenge (checked by listing formats: no warning). The minimum version
  is raised, the job log says so when the challenge fails, and troubleshooting.md explains the fix.
- **Formats are extracted once per video** and reused for every section (`process_ie_result` on the cached,
  unprocessed info); a failed download drops the entry and extracts again.
- **Regions are downloaded together, several at once** (`moments.download_workers`, default 2), before any is
  analysed, so the waiting overlaps; with one worker it stays one by one with live progress.
- **Close regions are one download** (`moments.merge_gap_s`, default 15 s, never above the longest region).
- **Analysis footage is small**: regions are fetched at `moments.analysis_height` (default 480); only the
  seconds of a clip that is kept are fetched again at 1080p. The region file is deleted once the clip is cut.
- **Smaller defaults**: regions of at most 120 s (was 180) and at most one and a half times the clips asked
  for are rated (was twice).
- Not done: replacing ffmpeg's section download by yt-dlp's own downloader plus a local cut would download
  the whole file, which this ADR forbids; and the chat replay cannot be sampled because its pages are
  chained by continuation tokens (each page names the next).

## Speed, second round (2026-11-26)

After the first round a 2-clip scan of a 100-minute VOD took 12 minutes. Measured per stage, most of the
time was the analysis of each region: the production settings transcribe with large-v3 plus a second model
(large-v3-turbo) plus Demucs voice isolation plus an AI review of the subtitles, for every region, kept or
not. Changes:

- **Quick transcription to choose, full transcription to publish.** Regions are transcribed with the primary
  model alone (one pass, the same loaded model, no AI review); a clip that is kept is transcribed again on
  its own footage with the full pipeline. The expensive pipeline now runs on 15-60 s per kept clip instead of
  up to 120 s per region.
- **Analysis starts as soon as a region has arrived**, while the others are still downloading
  (`application/parallel.in_completion_order`); the full-quality copies of the chosen clips are downloaded
  in parallel too, and each is rendered as soon as it is there.
- **The comments and the audio track are fetched in the background** while the chat replay is read
  (`application/moment_plan`), so the slowest source sets the time instead of their sum.
- **Rendering uses NVENC when it works** (one test encode per process; a failure falls back to x264 for
  good). On the development PC NVENC is refused today: ffmpeg 9 needs NVIDIA driver 610+, the PC has 591.

What remains is fixed by the inputs: the chat replay download (its pages are chained), one Whisper pass per
region, two LLM calls per region (trim and rating), and per kept clip one full transcription, one hook and
one encode.

## Speed, third round: one AI model at a time (2026-11-26)

Measured in Ollama's log during a 3-clip scan: every kept clip made Ollama swap models twice (the subtitle
model qwen2.5:14b, 9.0 GB, for the review, then the judge model gemma3:12b, 8.2 GB, for the hook). The two do
not fit in 16 GB next to Whisper, so each swap evicts one (about 2 s) and loads the other (10.5 s): 6 swaps,
about 75 s, 11 % of the scan. The analysis of the regions swaps nothing (one LLM; Whisper and Demucs stay
loaded in the process).

- **Kept clips are finished step by step for all of them**: full-quality copies (downloaded together), then
  speech recognition, then the AI review of the subtitles, then the hooks, then the encodes. Each model is
  loaded once per scan instead of once per clip (`VodScanner._finished`; `SubtitlePipeline.transcribe` and
  `finish` split recognition from the review).
- **The analysis stays overlapped with the downloads**: with no swap to save there, a separate download
  phase would only add waiting.
- **The analysis cut uses the encoder chain too** (NVENC when it works). What still runs on the CPU in the
  critical path is the x264 encode (until the NVIDIA driver allows NVENC) and the re-encode yt-dlp does at
  section cuts (`force_keyframes_at_cuts`); face detection (12 frames) and loudness normalisation take well
  under a second.

## Speed, fourth round: no idle wait for the chat (2026-11-26)

- **The chat replay loads in the background** with the other network sources (`application/plan_session`).
  As soon as the comments, the audio and the heatmap are in, the regions they point at are downloaded and
  analysed one by one until the chat is in; the plan built from every signal then adds only the regions not
  analysed yet (overlapping ones are skipped). Early regions are rated without chat lines (the chat is not
  there yet) and compete with the others for the best clips.
- **Every scan writes its time per step to the job log** ("Time per step: chat source 154.0 s · quick
  transcription 41.2 s (5×) · …", `application/step_times`), so the next optimisation starts from numbers.
- **One model for the whole scan by default**: an empty subtitle model means the judge's model (the
  owner's settings already used qwen2.5:14b everywhere; `config.toml` now does too for new installs).

## Speed, fifth round: section downloads at network speed (2026-11-27)

Measured on one 114 s section (480p) of the GTA VI VOD: ffmpeg reading it from YouTube took 88 s
whether alone, next to the chat download, or with the re-encode at the cuts switched off (so neither
contention nor encoding: YouTube holds that kind of read to about the playback speed). yt-dlp's own
downloader fetched the same file at 7.5-8.3 MB/s.

- **Sections come from the DASH files' fragment index** (`adapters/youtube/dash_sections`): the head
  (`ftyp` + `moov` + `sidx`) gives every fragment's time and byte size; only the covering bytes are fetched,
  through yt-dlp's downloader with a `Range` header, in 4 MB pieces four at a time (one long request is
  slowed down too); ffmpeg cuts the exact window locally. Result: 114 s section in 15 s (was 88 s), a 20 s
  1080p clip in 9 s. Videos without such files fall back to ffmpeg reading the section.
- **Checked for accuracy** against the full audio track cut locally: the sections start within 0.05 s (the
  measurement's resolution) at 5, 50 and 95 minutes. HLS playlists were tried first and dropped: their
  timeline drifted 3 to 6 s from the player's (and so from chat, comments and loudness).
- **GPU encode, CPU decode** (measured on a 45 s 1080p60 clip, facecam layout, captions, ffmpeg 8.0 on an
  RTX 4060 Ti with driver 591): x264 veryfast rendered it in 13.8 s, NVENC p5 in 8.0 s with CPU decoding
  and in 10.7 s with NVDEC (`-hwaccel cuda`): the frames go back to memory for the crop, scale and caption
  filters, and decoding 1080p H.264 on the CPU takes 2.2 s against 5.2 s through NVDEC. For a plain cut
  NVDEC with frames kept on the GPU was no faster (5.3 s against 5.4 s). So NVENC encodes and the CPU
  decodes. NVENC uses CQ = CRF + 6: about x264's file size (32 against 29 MB) at a higher SSIM against a
  slow CRF 16 reference (0.991 against 0.989).
- **Frames beyond 30 fps are dropped before the filters** (`fps=30` opens the graph), not after them by
  `-r 30`: half the filter and encode work on 60 fps sources. Render of that clip: 15.6 s before this
  round, 8.1 s after (2.9 s of it is the face search).
- **The face search uses YuNet instead of the Haar cascade** (OpenCV's own detector, MIT, a 230 KB model
  bundled in the package; Ultralytics YOLO was considered and rejected: AGPL-3.0 against ViceCut's MIT, and
  its face models are third-party, mostly trained on the non-commercial WIDER FACE set). The streamer's face
  is the one that stays in place across frames, not the largest one (a cut-scene close-up was the largest
  face in one sample); five frames are sampled, and the search stops after three when they agree. On the
  45 s clip with a webcam: 0.28 s (was 2.9 s), same webcam found. On six 30 s clips of a VOD without a
  webcam: 0.7-0.9 s each, "no face" on five (one static cut-scene face, small and central, so the layout is
  the blurred background anyway), where the Haar cascade reported faces at random places in all six.
- The system ffmpeg 9 needs NVIDIA driver 610+ for NVENC; `[app] ffmpeg_dir` / `VICECUT_FFMPEG_DIR` points
  ViceCut (and yt-dlp) at a folder with a build that matches the installed driver (ffmpeg 8.0: 570+).

## Judging on the audience, and always clips to review (2026-11-27)

Three scans of GTA VI videos made no clip at all: the AI judge (qwen2.5:14b) rated all 17 moments 0-5
against the bar of 6. Measured causes, from the job logs and a bench that re-judged the same moments
(plus the 12 strongest chat bursts the scans had left out) with the same inputs:

- **The judge only saw the transcript and was told to give 0 to "another game"**: it gave 0 when the
  speech did not name GTA, and rated a streamer talking over a scene it cannot see as dull. The
  old prompt rated the strongest chat bursts 2-6.
- **The early pass rated regions before the chat was in**: those were the regions of the loudness
  and the comments, where the chat was 0.3-2.5 times its average, while the real bursts were 3.4-4.8
  times; they were judged without any chat at all.
- **One bar for everything**: no moment at 6 meant no clip, whatever was asked for.

Decisions:

- **The judge is told why the moment was chosen, as plain facts** (`domain.audience_evidence`): the chat
  rate in the region plus 15 s (viewers type after the event) against the stream's average, YouTube's
  Most replayed, the comments that name the moment (they say what happened on screen), the loudness. The
  prompt says it cannot see the picture, the video is GTA VI, 0 is only for sensitive content, and how to
  read each number (loudness is weak evidence); the reason is written before the score. Bench, two runs
  each: chat bursts went from 2-6 to 6-9, loud-only regions stayed at 1-3, the ranking puts the bursts
  first. Interpreting words in the evidence ("chat bùng nổ") made it rate everything 7-8, so the lines
  are numbers only.
- **The early pass only downloads, transcribes and trims**; every region is rated once the chat is in.
- **The best clips are chosen among all the rated ones**: at the bar first, then by the AI's score, then
  by the audience score. Clips under the bar fill up to the number asked for, each with a note in the
  job log; a 0 is never used. Publishing stays `dry_run` by default, so these go to review.
- **A premiere's chat replay is used too**: YouTube reports a premiere as `not_live` but offers its chat
  replay as the `live_chat` track; the scan skipped it (502 messages, 11 bursts on one of the videos).

Result, the same three videos scanned again with the same settings: 3 clips each (was 0), every clip
at the bar on the two with a chat replay; on the upload without chat or Most replayed, two of the three
fill up from under the bar (scores 5 and 3), which is what the signals there can support.

## Consequences

- The scan's download volume drops from "the whole chat + a window per candidate" to "the audio track + a
  region per candidate"; the chat replay is still downloaded for live replays (it is the only signal with
  second-level precision).
- Regions are up to 120 s and are transcribed in full, so transcription work per candidate grows against the
  old 45 s window; fewer candidates are processed.
- The heatmap source is cheap but rarely available for this product's content; it is kept because it costs
  nothing and helps on popular regular videos.
- Loudness is the least proven signal. It is kept at a low weight and its regions are capped; the per-source
  statistics are how to decide whether to keep it.
