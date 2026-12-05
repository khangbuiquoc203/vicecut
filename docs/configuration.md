# Configuration

Almost everything is configured in the web UI (**Settings**), stored in the database and applied while the
engine runs where possible. This page lists every setting with its default, limits and when a change takes
effect. It is generated from the code by `python python/scripts/generate_config_docs.py`; do not edit it by hand.

**When a change applies:** *immediately* = the next clip, tick or candidate uses it; *new sessions* = live
streams started after saving; *engine restart* = needs an engine restart.

Settings that stay in `config.toml` (data folder, log level, TikTok selectors, fonts folder, ...) are shown
read-only under **Settings > System**. On the first run Studio imports `config.toml` once; afterwards the
database wins. Secrets (API keys, tokens, optional YouTube cookies) are write-only in the UI and may also
come from environment variables: see `.env.example`.

Fields marked **Vietnamese** hold text the audience sees (hashtags, caption template, hype words, search
queries): keep them in Vietnamese.

## Chat detection

| Setting | Name | Default | Limits | Applies | What it does |
|---|---|---|---|---|---|
| `detection.ratio_small_channel` | Burst ratio (small channels) | `3.0` | 1.2 to 10 × | new sessions | How many times faster than usual chat must get before a moment counts, on small channels. Lower = more clips, more noise. |
| `detection.ratio_large_channel` | Burst ratio (large channels) | `1.8` | 1.1 to 10 × | new sessions | The same for big channels, where chat is always busy. Must not be higher than the small-channel ratio. |
| `detection.min_burst_rate` | Minimum chat speed | `0.8` | 0.1 to 20 msg/s | new sessions | Ignore bursts slower than this, so a quiet chat going from 1 to 3 messages is not a moment. |
| `detection.debounce_s` | Gap between moments | `45.0` | 5 to 600 s | new sessions | After a moment, wait this long before catching the next one from the same stream. |
| `detection.burst_window_s` | Burst window | `5.0` | 1 to 60 s | new sessions | How many seconds of chat are compared against the usual pace. |
| `detection.baseline_window_s` | Usual pace window | `300.0` | 30 to 1800 s | new sessions | How far back the usual chat pace is measured. |
| `detection.warmup_s` | Warm-up | `60.0` | 0 to 600 s | new sessions | Nothing is caught during the first seconds of a session while the usual pace is learned. |
| `detection.pre_roll_s` | Seconds before the reaction | `30.0` | 0 to 170 s | new sessions | How much of what happened before chat exploded goes into the clip. |
| `detection.post_roll_s` | Seconds after the reaction | `15.0` | 0 to 170 s | new sessions | How much of the reaction itself goes into the clip. Before + after must be 180 s or less. |
| `detection.min_chat_score` | Minimum chat score | `0.45` | 0 to 1 | immediately | Moments whose chat reaction scores lower are dropped before any AI or rendering work. Lower = more clips, more noise. |
| `detection.sample_size` | Chat sample for the AI | `40` | 5 to 200 messages | immediately | How many chat messages are shown to the AI judge with each moment. |
| `detection.hype_terms` | Hype words | `vãi, vl, vcl, đỉnh, kkk, =)), :)), haha, hahaha, clip, ối...` | - | immediately | Words that signal excitement in chat (vãi, đỉnh, =))…). Each one raises the chat score. **Vietnamese**. |

## AI

| Setting | Name | Default | Limits | Applies | What it does |
|---|---|---|---|---|---|
| `ai.transcribe_enabled` | Transcribe speech | `on` | - | immediately | Write subtitles from what the streamer says. Off = no subtitles and a weaker AI judgement. |
| `ai.whisper_model` | Whisper model | `small` | - | immediately | The speech model. Bigger models are more accurate and slower. The first clip after a change is slower while it loads. |
| `ai.whisper_device` | Device | `auto` | auto / cuda / cpu | immediately | Where Whisper runs. Auto picks the GPU when there is one. |
| `ai.whisper_compute_type` | Precision | `int8` | int8 / int8_float16 / float16 / float32 | immediately | float16 is best on an NVIDIA GPU; int8 is fastest on a CPU. |
| `ai.language` | Spoken language | `vi` | - | immediately | Language code of the streams (vi). |
| `ai.vocabulary` | Names and slang | `GTA 6, GTA VI, Vice City, Jason, Lucia, Leonida, anh em` | - | immediately | Words Whisper should spell correctly: streamer names, games, local slang. **Vietnamese**. |
| `ai.secondary_models` | Extra models to cross-check | `(none)` | - | immediately | More transcripts the AI editor compares to fix mistakes. Each one adds time per clip. |
| `ai.vocal_isolation` | Voice isolation | `off` | off / primary / alternative | immediately | Separate the voice from game sound and music first (Demucs). Slower, more accurate. |
| `ai.judge_provider` | Judge | `llm` | llm / heuristic | immediately | LLM = an AI model scores and writes the copy. Heuristic = chat score only, no AI. |
| `ai.llm_base_url` | Model server | `http://localhost:11434/v1` | - | immediately | OpenAI-compatible address, e.g. Ollama at http://localhost:11434/v1. |
| `ai.llm_model` | Model | `qwen2.5:7b-instruct` | - | immediately | The model that scores clips and writes the hook, caption and hashtags. |
| `ai.llm_timeout_s` | Model timeout | `120.0` | 10 to 900 s | immediately | Give up on one model call after this long and fall back to the heuristic. |
| `ai.min_viral_score` | AI score a clip should reach | `6` | 0 to 10 | immediately | Scans of past videos use clips at this score first; clips under it only fill up to the number asked for (a 0 is never used). Live clips under it are not rendered. |
| `ai.hook_strategy` | Hook style | `auto` | auto / quote_first / creative | immediately | Auto picks the funniest; quote first prefers a line the streamer said; creative writes a title. |
| `ai.hook_candidates` | Hook candidates | `6` | 2 to 10 | immediately | How many hooks the AI writes before picking one. |
| `ai.hook_max_chars` | Hook length | `55` | 20 to 90 chars | immediately | The longest on-screen title allowed. |
| `ai.hook_generate_temperature` | Hook creativity | `0.8` | 0 to 2 | immediately | Higher = more surprising hooks, also more misses. |
| `ai.hook_select_temperature` | Hook choice randomness | `0.2` | 0 to 2 | immediately | Keep low so the best hook wins. |
| `ai.hook_banned_terms` | Words never used in the hook | `địt, lồn, cặc, buồi, đĩ, đụ má, con đĩ, mọi rợ` | - | immediately | The big on-screen title never contains these. **Vietnamese**. |
| `ai.hook_min_quote_similarity` | Quote accuracy | `0.8` | 0.5 to 1 | immediately | How closely a quoted hook must match what was really said. |
| `ai.hook_model` | Hook model | `(blank)` | - | immediately | Leave empty to use the judge model. |
| `ai.subtitle_ai_review` | AI subtitle review | `on` | - | immediately | The AI fixes recognition mistakes and splits lines by meaning. |
| `ai.subtitle_censor` | Mask profanity | `on` | - | immediately | Swear words are shown as đ** in subtitles, hook and caption. |
| `ai.subtitle_extra_profanity` | More words to mask | `(none)` | - | immediately | Added to the built-in list. **Vietnamese**. |
| `ai.subtitle_model` | Subtitle model | `(blank)` | - | immediately | Leave empty to use the judge model. |
| `ai.vision_model` | Picture check model | `gemma3:12b` | - | immediately | An AI model that sees images (e.g. gemma3:12b). It drops clips of another game and tells the hook writer what is on screen. Leave empty to skip the check. |
| `ai.llm_parallel` | AI requests at once | `4` | 1 to 8 | immediately | How many requests are sent to the AI server together. Ollama answers several at once much faster than one after another (4: about 2.3 times as fast). Set OLLAMA_NUM_PARALLEL on the server to at least this. |

## Rendering

| Setting | Name | Default | Limits | Applies | What it does |
|---|---|---|---|---|---|
| `render.layout` | Layout | `auto` | auto / facecam_stack / center_crop / blur_background | immediately | Auto finds the webcam and stacks it over the gameplay, crops on a big face, or blurs the background. |
| `render.font` | Font | `Noto Sans` | - | immediately | Must support Vietnamese accents (Noto Sans, Be Vietnam Pro…). |
| `render.font_size` | Subtitle size | `76` | 24 to 160 px | immediately | Size of the subtitle text on a 1080×1920 video. |
| `render.hook_font_size` | Hook size | `84` | 24 to 160 px | immediately | Size of the title shown at the start. |
| `render.uppercase` | Uppercase subtitles | `off` | - | immediately | Show subtitles in capital letters. |
| `render.word_grouping` | Keep compound words together | `on` | - | immediately | Vietnamese words of two syllables never split across lines. |
| `render.max_line_chars` | Line length | `22` | 8 to 40 chars | immediately | Characters per subtitle line before it wraps. |
| `render.hook_s` | Hook time | `2.5` | 1 to 10 s | immediately | The hook stays on screen at least this long. |
| `render.hook_max_s` | Maximum hook time | `4.0` | 1 to 10 s | immediately | Long hooks stay longer, up to this. |
| `render.hook_chars_per_s` | Hook reading speed | `15.0` | 5 to 40 chars/s | immediately | Characters a viewer reads per second; sets how long a long hook stays. |
| `render.primary_colour` | Subtitle colour | `&H00FFFFFF` | - | immediately | ASS colour &HAABBGGRR (white = &H00FFFFFF). |
| `render.highlight_colour` | Highlight colour | `&H0000FFFF` | - | immediately | Colour of the word being spoken and of quotes in the hook (yellow = &H0000FFFF). |
| `render.max_duration_s` | Maximum clip length | `60.0` | 10 to 180 s | immediately | Longer moments are trimmed to this. |
| `render.crf` | Video quality | `20` | 0 to 51 | immediately | Lower = better quality, bigger files. 18–23 is a good range. |
| `render.preset` | Encoding speed | `veryfast` | ultrafast / superfast / veryfast / faster / fast / medium / slow | immediately | Slower presets make smaller files at the same quality. |
| `render.credit_template` | Credit line | `🎮 GTA 6 · {streamer}` | - | immediately | Shown on the video; {streamer} becomes the channel name. **Vietnamese**. |

## Publishing

| Setting | Name | Default | Limits | Applies | What it does |
|---|---|---|---|---|---|
| `publishing.mode` | Publishing mode | `dry_run` | dry_run / browser / official | immediately | Dry run writes files only and is the safe default. Browser posts through your own logged-in TikTok and may breach TikTok's terms. Official uses TikTok's API. Both posting modes are experimental and not verified by the maintainers. |
| `publishing.paused` | Pause posting | `off` | - | immediately | Nothing is posted while this is on; approved clips wait in the Publishing queue and go out in order once you resume. Also on the Publishing page. |
| `publishing.max_per_day` | Posts per day | `6` | 1 to 50 posts | immediately | The most posts per account in 24 hours. |
| `publishing.min_spacing_min` | Time between posts | `90` | 0 to 1440 min | immediately | Wait at least this long between two posts on the same account. |
| `publishing.hold_auto_discovered` | Review clips from discovered channels | `on` | - | immediately | Clips from channels ViceCut found by itself wait for your approval. |
| `publishing.publish_interval_s` | Queue check interval | `60` | 10 to 3600 s | immediately | How often the queue is checked for posts that are due. |
| `publishing.caption_template` | Caption template | `{caption}
{hashtags}
🎥 Nguồn: {streamer}` | - | immediately | {caption}, {hashtags}, {streamer} and {hook} are filled in for each clip. **Vietnamese**. |
| `publishing.base_hashtags` | Hashtags on every post | `#gta6, #gtavi, #xuhuong, #fyp` | - | immediately | Added to the hashtags the AI writes. **Vietnamese**. |

## Live discovery

| Setting | Name | Default | Limits | Applies | What it does |
|---|---|---|---|---|---|
| `discovery.enabled` | Find live streams automatically | `on` | - | immediately | Search YouTube for Vietnamese streamers and YouTubers playing GTA 6. A stream that is not in Vietnamese, or whose title is not about GTA 6, is skipped. |
| `discovery.queries` | Search terms | `gta 6 live việt nam, livestream gta 6 việt, chơi gta 6 tr...` | - | immediately | What is typed into YouTube's live search. **Vietnamese**. |
| `discovery.min_viewers` | Minimum viewers | `300` | 0 to 1e+06 viewers | immediately | Ignore live streams with fewer viewers. |
| `discovery.max_results_per_query` | Results per search | `15` | 1 to 50 | immediately | How many results of each search are checked. |
| `discovery.require_vietnamese` | Vietnamese streams only | `on` | - | immediately | Skip streams whose title is not Vietnamese. |

## GTA VI videos

| Setting | Name | Default | Limits | Applies | What it does |
|---|---|---|---|---|---|
| `videos.enabled` | Search for GTA VI videos | `on` | - | immediately | Look for new GTA VI videos on YouTube every few hours and list them on the Discover page. |
| `videos.queries` | Search terms | `gta 6 việt nam, chơi gta 6, gta 6 tập, gta 6 trực tiếp, g...` | - | immediately | What ViceCut types into YouTube's search (newest videos of this week first). Vietnamese terms find Vietnamese creators. **Vietnamese**. |
| `videos.max_results_per_query` | Results per search term | `20` | 5 to 50 | immediately | How many results of each search are looked at. |
| `videos.max_age_days` | Newer than | `7` | 1 to 60 days | immediately | Older videos are not suggested: trends move fast. |
| `videos.min_duration_min` | Longer than | `10` | 1 to 180 min | immediately | Shorter videos (Shorts, trailers) are skipped: there is not enough to cut. |
| `videos.require_vietnamese` | Vietnamese videos only | `on` | - | immediately | The title or the channel name must be Vietnamese, since the subtitles are Vietnamese. |
| `videos.interval_min` | Search every | `180` | 30 to 1440 min | immediately | How often the search runs while ViceCut is open. |
| `videos.scan_followed` | Scan the followed streamers' videos | `on` | - | immediately | After each search, the followed streamers' new GTA VI videos (finished live streams and uploads) are scanned without asking. A video is scanned only once. |
| `videos.auto_scan` | Scan the best other videos automatically | `off` | - | immediately | After each search, also scan the most watched new videos of other channels without asking. Uses the GPU; off by default. |
| `videos.auto_scan_per_day` | Automatic scans per day | `5` | 1 to 20 videos | immediately | At most this many videos are scanned automatically each day, the followed streamers' first. |
| `videos.clips_per_hour` | Clips per hour of video | `5` | 1 to 20 clips | immediately | A scan aims for this many clips per hour of the video's length: a 3-hour stream at 5 an hour gives 15 clips (at most 40). |

## Live recording

| Setting | Name | Default | Limits | Applies | What it does |
|---|---|---|---|---|---|
| `live.enabled` | Record live streams | `off` | - | immediately | Off: ViceCut only scans finished videos (the followed streamers' and the ones found). On: it also records your streamers while they are live. |
| `live.max_sessions` | Streams recorded at once | `4` | 1 to 16 sessions | immediately | More streams need more CPU, network and disk. |
| `live.poll_interval_s` | Check for lives every | `120` | 30 to 3600 s | immediately | How often followed channels are checked for a live stream. |
| `live.segment_s` | Recording segment length | `10` | 2 to 60 s | engine restart | Length of each recorded piece of the live buffer. |
| `live.retention_s` | Live buffer | `900` | 120 to 7200 s | engine restart | How much of each live stream is kept on disk; must hold a whole clip. |
| `live.latency_s` | Extra delay | `0.0` | 0 to 120 s | engine restart | Add this when chat runs ahead of the video. |

## Finding moments

| Setting | Name | Default | Limits | Applies | What it does |
|---|---|---|---|---|---|
| `moments.use_chat` | Use chat replay | `on` | - | immediately | Look for bursts of chat in a finished live stream. Only live replays have chat. |
| `moments.use_comments` | Use timestamps in comments | `on` | - | immediately | Viewers write times like 12:34 in comments. Clusters of them point at moments. Skipped when comments are off or too few have a time. |
| `moments.use_heatmap` | Use YouTube 'Most replayed' | `on` | - | immediately | The replay curve YouTube shows over the progress bar. Only some videos have it (mostly very popular ones), never finished live streams so far. |
| `moments.use_loudness` | Use audio loudness | `on` | - | immediately | Shouting, laughing and big moments from the sound. Downloads only the audio track (about 0.45 MB per minute), never the video. |
| `moments.use_speech` | Read the streamer's speech | `on` | - | immediately | For videos without a chat replay (uploads): the whole video is transcribed with a fast model and the AI picks the lines worth a clip. Takes a few minutes per hour of video. |
| `moments.weight_chat` | Chat weight | `1.0` | 0 to 2 | immediately | How much chat counts when sources are combined. 0 = ignore it. |
| `moments.weight_comments` | Comments weight | `0.8` | 0 to 2 | immediately | How much comment timestamps count. Scaled down automatically when few comments have a time. |
| `moments.weight_heatmap` | Most replayed weight | `0.7` | 0 to 2 | immediately | How much YouTube's replay curve counts. |
| `moments.weight_loudness` | Loudness weight | `0.5` | 0 to 2 | immediately | How much loudness counts. Lower than the others by default: loud is not always good. |
| `moments.weight_speech` | Speech weight | `0.9` | 0 to 2 | immediately | How much the lines the AI picked in the speech count. |
| `moments.speech_model` | Speech reading model | `large-v3-turbo` | - | immediately | The Whisper model the whole video is transcribed with. A fast one: only the moments are chosen from it. |
| `moments.comments_limit` | Comments to read | `500` | 50 to 2000 comments | immediately | The top comments fetched per video (no replies). |
| `moments.loudness_min_db` | Loudness above background | `6.0` | 3 to 20 dB | immediately | A second counts as loud when it is this much louder than the surrounding minutes. Higher = fewer, clearer peaks. |
| `moments.loudness_min_s` | Loud for at least | `2.0` | 1 to 10 s | immediately | A loud peak must last this long, so a single bang is ignored. |
| `moments.heatmap_min_value` | Most replayed minimum | `0.5` | 0 to 1 | immediately | Only parts of the replay curve at or above this level (0-1) can be peaks. |
| `moments.heatmap_prominence` | Most replayed prominence | `0.15` | 0 to 1 | immediately | A peak must stand this far above the typical level of the curve. |
| `moments.region_padding_s` | Region padding | `20.0` | 5 to 80 s | immediately | Seconds downloaded before and after each peak. The AI then picks the exact clip inside. |
| `moments.max_region_s` | Longest region | `120.0` | 30 to 180 s | immediately | A region is never longer than this. |
| `moments.min_gap_s` | Minimum gap between regions | `30.0` | 10 to 300 s | immediately | Peaks closer than this become one region. |
| `moments.merge_gap_s` | Join regions closer than | `15.0` | 0 to 60 s | immediately | Two regions with less than this between them are downloaded as one (when together they are not longer than the longest region). 0 = never. |
| `moments.skip_edges_pct` | Ignore start and end | `2.0` | 0 to 20 % | immediately | Percent of the video ignored at each end (intros and outros are loud and replayed but rarely good clips). |
| `moments.max_regions` | Regions for the AI | `0` | 0 to 30 regions | immediately | How many regions are downloaded and rated per scan. 0 = one and a half times the number of clips asked for. Regions found by several sources go first. |
| `moments.loudness_only_max` | Regions from loudness alone | `0` | 0 to 20 regions | immediately | Limit for regions that only loudness found. 0 = as many as the clips asked for. |
| `moments.ai_trim` | AI picks the exact clip | `on` | - | immediately | The AI chooses where the clip starts and ends inside the region, at sentence boundaries. Off = a window around the peak. |
| `moments.clip_min_s` | Shortest clip | `30.0` | 5 to 60 s | immediately | The AI's choice must be at least this long, otherwise the default window is used. |
| `moments.clip_max_s` | Longest clip | `45.0` | 15 to 120 s | immediately | The AI's choice must be at most this long, otherwise the default window is used. |
| `moments.analysis_height` | Analysis video height | `480` | 144 to 1080 px | immediately | Regions are downloaded at this height to be transcribed and rated; only the clips that are kept are downloaded again in full quality. Lower is faster. |
| `moments.download_workers` | Regions downloaded at once | `2` | 1 to 4 at once | immediately | Several regions are downloaded in parallel. YouTube may slow a single connection down; 1 turns this off. |

## Notifications

| Setting | Name | Default | Limits | Applies | What it does |
|---|---|---|---|---|---|
| `notifications.telegram_enabled` | Telegram notifications | `off` | - | immediately | Get a message when a clip is ready for review or a post fails. |
| `notifications.telegram_chat_id` | Telegram chat id | `(blank)` | - | immediately | The chat or channel to send to, e.g. -1001234567890. |

## Storage

| Setting | Name | Default | Limits | Applies | What it does |
|---|---|---|---|---|---|
| `storage.max_gb` | Storage limit | `50` | 0 to 100000 GB | immediately | The most the data folder may use. Over it, the oldest finished clips (published or rejected) lose their files first; clips waiting for review or posting are never touched. If that is not enough, new scans wait. 0 = no limit. |
| `storage.keep_days` | Keep finished clips | `30` | 0 to 3650 days | immediately | Days a published or rejected clip keeps its video and footage. Footage a cut-short scan left behind goes after a day. 0 = keep them until the limit needs the space. |
