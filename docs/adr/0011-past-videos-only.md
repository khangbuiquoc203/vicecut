# ADR 0011: Past videos only, each scanned once, five clips an hour

- Status: accepted (2026-11-29)
- Context: the owner wants ViceCut to cut finished videos only, not live streams:
  - a video scanned before must never be scanned again;
  - a scan should give about 5 clips per hour of video;
  - each clip should be 30-45 s long.
  Before this:
  - the engine recorded followed streamers while they were live, and their finished videos were never
    looked at;
  - a scan made a fixed 3 clips;
  - clips were 15-60 s.

## Decision

- **Live recording is off by default** (`live.enabled = false`). The engine does not check for live
  streams, and recordings that are running stop when the switch is turned off. It can still be turned
  on.
- **The followed streamers' finished videos are found and scanned without asking**
  (`videos.scan_followed`, on by default).
  - Each search also reads the newest 10 entries of each followed channel's *Live* and *Videos* tabs,
    and keeps those that pass the usual filter: GTA VI in the title, longer than 10 min, newer than
    7 days, Vietnamese.
  - A found video remembers it came from a followed streamer (`FoundVideo.from_followed`).
  - The autopilot scans these first, newest first. Other found videos follow, still only when
    `videos.auto_scan` is on. Every automatic scan counts against `videos.auto_scan_per_day`, now 5 by
    default.
- **Every video is scanned once.** A scan that ends is recorded in `scanned_videos` (video id, title,
  clips made, when).
  - A scan job for a recorded video, started by hand or automatically, ends at once with "Already
    scanned on …: skipped". The video id is read from any YouTube link (`watch?v=`, `youtu.be/`,
    `/live/`, `/shorts/`).
  - A scan that fails is not recorded, so it can run again. A scan that finds nothing is recorded: it
    ended.
  - Found videos that already have moments were already never suggested again; that stays.
  - **One scan at a time.** The job runner runs two jobs at once. The first real run started two
    4.4-hour videos side by side, and two scans do not fit in the GPU together. A scan now waits
    for the one before it. It checks the record once its turn comes, so a duplicate that waited is
    skipped.
  - A followed video's automatic scan that has not finished 6 h after it started is started again.
    Such a scan failed, or a restart cut it short; it would otherwise stay marked as scanned forever.
- **Clips per hour of video** (`videos.clips_per_hour`, default 5, `domain.clip_budget`).
  - A scan without a set number aims for `round(5 × hours)` clips: at least 1, at most 40 (an
    8-hour stream). Halves round up.
  - The Scan VOD dialog's number is now optional; empty means this setting. A set number may go up to
    40.
  - The region budget already grows with the number of clips (1.5× the clips asked for). The picture
    check looks at twice the clips asked for (ADR 0010).
- **Clips are 30-45 s** (`moments.clip_min_s` / `clip_max_s` defaults). The AI cut is stretched or
  shortened to fit, as before.

## Consequences

- A 3-hour stream gives about 15 clips. Its scan takes longer, since every kept clip gets the full
  transcription, the hook and an encode.
- A followed streamer's new stream is scanned within one search interval (`videos.interval_min`, 3 h)
  after it ends.
- A video behind a YouTube sign-in wall (age restriction) cannot be checked and is skipped, as before.
- To scan a video again on purpose, its row in `scanned_videos` has to be deleted. There is no button
  for that.
- Databases that saved their settings earlier keep their own clip length (15-60 s) until it is changed
  in Settings.
