# ADR 0008: GTA VI videos instead of live streams

- Status: accepted (owner decision, 2026-11-26)
- Context: the product is renamed **ViceCut** (display name only: the Python package, the `vicecut`
  command and the `VICECUT_*` variables stay so existing installs keep working; `vicecut` is an alias)
  and narrowed to one subject, GTA VI. The owner wants clips cut from **videos**: finished live streams
  and regular uploads. Following streams that are live right now is no longer the focus. "GTA" is a
  registered trademark, so it is not part of the product name (hashtags and prompts may use it).

## Decision

- **Find videos, not streams.** A `VideoFinder` (application) searches YouTube for each configured
  query, sorted by upload date, and keeps a video only when the pure rule `VideoFilter` (domain) accepts
  it: the title is about GTA VI (`domain.topics.mentions_gta6`), the title or channel is Vietnamese,
  it is at most `max_age_days` old (default 7), at least `min_duration_min` long (default 10, which drops
  Shorts and trailers), and it was not scanned before. Accepted videos are stored as `FoundVideo`
  (table `found_videos`); a video is never suggested twice.
- **The user picks, autopilot optional.** The Discover page lists new found videos with views, length,
  age and whether it was a live stream; **Scan** starts the usual `scan_vod` job and marks the video
  scanned, **Dismiss** hides it. A switch `videos.auto_scan` (off by default) lets a background loop scan
  the best new videos itself (most views per hour first), at most `auto_scan_per_day` a day, so the GPU
  is not busy all day without consent.
- **Searching is a job** (`find_videos`): the "Search now" button and the background loop both run it,
  so its progress and log appear on the Jobs page like any other work.
- **Settings:** a new section `videos` (enabled, queries, filters, interval, autopilot and its daily cap,
  clips per video). The existing live discovery is left as it is for people who still run the engine.

## Consequences

- One flat YouTube search per query (a few seconds each) plus a metadata request for each candidate that
  passed the cheap checks (title, length, channel): a search round costs well under a minute.
- The live engine keeps working but is no longer what the setup and the docs lead with.
