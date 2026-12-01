"""The table of user settings (one ``FieldSpec`` per field). See ``settings_schema``."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from vicecut.domain.settings_schema import ApplyLevel, FieldKind, FieldSpec
from vicecut.domain.settings_videos import VIDEO_FIELDS

_K, _A = FieldKind, ApplyLevel
_NEW, _RESTART = _A.NEW_SESSIONS, _A.ENGINE_RESTART
_COLOUR = r"&H[0-9A-Fa-f]{8}"


_CORE: tuple[FieldSpec, ...] = (
    # Detection: the spike detector is built when a live session starts.
    FieldSpec(
        "detection.ratio_small_channel",
        _K.FLOAT,
        apply=_NEW,
        minimum=1.2,
        maximum=10,
        step=0.1,
        unit="×",
    ),
    FieldSpec(
        "detection.ratio_large_channel",
        _K.FLOAT,
        apply=_NEW,
        minimum=1.1,
        maximum=10,
        step=0.1,
        unit="×",
    ),
    FieldSpec(
        "detection.min_burst_rate",
        _K.FLOAT,
        apply=_NEW,
        minimum=0.1,
        maximum=20,
        step=0.1,
        unit="msg/s",
    ),
    FieldSpec(
        "detection.debounce_s", _K.FLOAT, apply=_NEW, minimum=5, maximum=600, step=5, unit="s"
    ),
    FieldSpec(
        "detection.burst_window_s",
        _K.FLOAT,
        apply=_NEW,
        minimum=1,
        maximum=60,
        step=1,
        unit="s",
        advanced=True,
    ),
    FieldSpec(
        "detection.baseline_window_s",
        _K.FLOAT,
        apply=_NEW,
        minimum=30,
        maximum=1800,
        step=10,
        unit="s",
        advanced=True,
    ),
    FieldSpec(
        "detection.warmup_s",
        _K.FLOAT,
        apply=_NEW,
        minimum=0,
        maximum=600,
        step=5,
        unit="s",
        advanced=True,
    ),
    FieldSpec(
        "detection.pre_roll_s", _K.FLOAT, apply=_NEW, minimum=0, maximum=170, step=1, unit="s"
    ),
    FieldSpec(
        "detection.post_roll_s", _K.FLOAT, apply=_NEW, minimum=0, maximum=170, step=1, unit="s"
    ),
    FieldSpec("detection.min_chat_score", _K.FLOAT, minimum=0, maximum=1, step=0.01, slider=True),
    FieldSpec(
        "detection.sample_size",
        _K.INT,
        minimum=5,
        maximum=200,
        step=1,
        unit="messages",
        advanced=True,
    ),
    FieldSpec("detection.hype_terms", _K.TAGS, content_vi=True, max_length=40, advanced=True),
    # AI: read for every clip; a new Whisper model is loaded lazily on the next clip.
    FieldSpec("ai.transcribe_enabled", _K.BOOL),
    FieldSpec("ai.whisper_model", _K.STR, required=True),
    FieldSpec("ai.whisper_device", _K.ENUM, choices=("auto", "cuda", "cpu"), advanced=True),
    FieldSpec(
        "ai.whisper_compute_type",
        _K.ENUM,
        choices=("int8", "int8_float16", "float16", "float32"),
        advanced=True,
    ),
    FieldSpec("ai.language", _K.STR, required=True, max_length=8, advanced=True),
    FieldSpec("ai.vocabulary", _K.TAGS, content_vi=True, max_length=60),
    FieldSpec("ai.secondary_models", _K.TAGS, max_items=3, advanced=True),
    FieldSpec(
        "ai.vocal_isolation", _K.ENUM, choices=("off", "primary", "alternative"), advanced=True
    ),
    FieldSpec("ai.judge_provider", _K.ENUM, choices=("llm", "heuristic")),
    FieldSpec("ai.llm_base_url", _K.STR, required=True, pattern=r"https?://[^\s/]+(/\S*)?"),
    FieldSpec("ai.llm_model", _K.STR, required=True),
    FieldSpec(
        "ai.llm_timeout_s", _K.FLOAT, minimum=10, maximum=900, step=10, unit="s", advanced=True
    ),
    FieldSpec("ai.min_viral_score", _K.INT, minimum=0, maximum=10, step=1, slider=True),
    FieldSpec("ai.hook_strategy", _K.ENUM, choices=("auto", "quote_first", "creative")),
    FieldSpec("ai.hook_candidates", _K.INT, minimum=2, maximum=10, step=1, advanced=True),
    FieldSpec("ai.hook_max_chars", _K.INT, minimum=20, maximum=90, step=1, unit="chars"),
    FieldSpec(
        "ai.hook_generate_temperature", _K.FLOAT, minimum=0, maximum=2, step=0.05, advanced=True
    ),
    FieldSpec(
        "ai.hook_select_temperature", _K.FLOAT, minimum=0, maximum=2, step=0.05, advanced=True
    ),
    FieldSpec("ai.hook_banned_terms", _K.TAGS, content_vi=True, max_length=40),
    FieldSpec(
        "ai.hook_min_quote_similarity", _K.FLOAT, minimum=0.5, maximum=1, step=0.01, advanced=True
    ),
    FieldSpec("ai.hook_model", _K.STR, advanced=True),
    FieldSpec("ai.subtitle_ai_review", _K.BOOL),
    FieldSpec("ai.subtitle_censor", _K.BOOL),
    FieldSpec("ai.subtitle_extra_profanity", _K.TAGS, content_vi=True, max_length=40),
    FieldSpec("ai.subtitle_model", _K.STR, advanced=True),
    FieldSpec("ai.vision_model", _K.STR),
    FieldSpec("ai.llm_parallel", _K.INT, minimum=1, maximum=8, step=1, advanced=True),
    # Rendering: read for every clip.
    FieldSpec(
        "render.layout",
        _K.ENUM,
        choices=("auto", "facecam_stack", "center_crop", "blur_background"),
    ),
    FieldSpec("render.font", _K.STR, required=True, max_length=80),
    FieldSpec("render.font_size", _K.INT, minimum=24, maximum=160, step=2, unit="px"),
    FieldSpec("render.hook_font_size", _K.INT, minimum=24, maximum=160, step=2, unit="px"),
    FieldSpec("render.uppercase", _K.BOOL),
    FieldSpec("render.word_grouping", _K.BOOL, advanced=True),
    FieldSpec("render.max_line_chars", _K.INT, minimum=8, maximum=40, step=1, unit="chars"),
    FieldSpec("render.hook_s", _K.FLOAT, minimum=1, maximum=10, step=0.5, unit="s"),
    FieldSpec("render.hook_max_s", _K.FLOAT, minimum=1, maximum=10, step=0.5, unit="s"),
    FieldSpec(
        "render.hook_chars_per_s",
        _K.FLOAT,
        minimum=5,
        maximum=40,
        step=1,
        unit="chars/s",
        advanced=True,
    ),
    FieldSpec("render.primary_colour", _K.STR, pattern=_COLOUR, max_length=10),
    FieldSpec("render.highlight_colour", _K.STR, pattern=_COLOUR, max_length=10),
    FieldSpec("render.max_duration_s", _K.FLOAT, minimum=10, maximum=180, step=5, unit="s"),
    FieldSpec("render.crf", _K.INT, minimum=0, maximum=51, step=1, advanced=True),
    FieldSpec(
        "render.preset",
        _K.ENUM,
        choices=("ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow"),
        advanced=True,
    ),
    FieldSpec("render.credit_template", _K.STR, content_vi=True, max_length=80),
    # Publishing: read on every enqueue / publish (the publisher is picked per post).
    FieldSpec("publishing.mode", _K.ENUM, choices=("dry_run", "browser", "official")),
    FieldSpec("publishing.paused", _K.BOOL),
    FieldSpec("publishing.max_per_day", _K.INT, minimum=1, maximum=50, step=1, unit="posts"),
    FieldSpec("publishing.min_spacing_min", _K.INT, minimum=0, maximum=1440, step=5, unit="min"),
    FieldSpec("publishing.hold_auto_discovered", _K.BOOL),
    FieldSpec(
        "publishing.publish_interval_s",
        _K.INT,
        minimum=10,
        maximum=3600,
        step=10,
        unit="s",
        advanced=True,
    ),
    FieldSpec(
        "publishing.caption_template", _K.TEXT, content_vi=True, required=True, max_length=2000
    ),
    FieldSpec("publishing.base_hashtags", _K.TAGS, content_vi=True, max_length=50, max_items=30),
    # Discovery: read on every engine tick.
    FieldSpec("discovery.enabled", _K.BOOL),
    FieldSpec("discovery.queries", _K.TAGS, content_vi=True, max_length=100, max_items=20),
    FieldSpec(
        "discovery.min_viewers", _K.INT, minimum=0, maximum=1_000_000, step=50, unit="viewers"
    ),
    FieldSpec(
        "discovery.max_results_per_query", _K.INT, minimum=1, maximum=50, step=1, advanced=True
    ),
    FieldSpec("discovery.require_vietnamese", _K.BOOL),
    # Live engine: limits read every tick; the recorder buffer is fixed while the engine runs.
    FieldSpec("live.enabled", _K.BOOL),
    FieldSpec("live.max_sessions", _K.INT, minimum=1, maximum=16, step=1, unit="sessions"),
    FieldSpec("live.poll_interval_s", _K.INT, minimum=30, maximum=3600, step=10, unit="s"),
    FieldSpec(
        "live.segment_s",
        _K.INT,
        apply=_RESTART,
        minimum=2,
        maximum=60,
        step=1,
        unit="s",
        advanced=True,
    ),
    FieldSpec(
        "live.retention_s", _K.INT, apply=_RESTART, minimum=120, maximum=7200, step=60, unit="s"
    ),
    FieldSpec(
        "live.latency_s",
        _K.FLOAT,
        apply=_RESTART,
        minimum=0,
        maximum=120,
        step=1,
        unit="s",
        advanced=True,
    ),
    # Moment selection for past videos: read at the start of each scan.
    FieldSpec("moments.use_chat", _K.BOOL),
    FieldSpec("moments.use_comments", _K.BOOL),
    FieldSpec("moments.use_heatmap", _K.BOOL),
    FieldSpec("moments.use_loudness", _K.BOOL),
    FieldSpec("moments.use_speech", _K.BOOL),
    FieldSpec("moments.weight_chat", _K.FLOAT, minimum=0, maximum=2, step=0.05, advanced=True),
    FieldSpec("moments.weight_comments", _K.FLOAT, minimum=0, maximum=2, step=0.05, advanced=True),
    FieldSpec("moments.weight_heatmap", _K.FLOAT, minimum=0, maximum=2, step=0.05, advanced=True),
    FieldSpec("moments.weight_loudness", _K.FLOAT, minimum=0, maximum=2, step=0.05, advanced=True),
    FieldSpec("moments.weight_speech", _K.FLOAT, minimum=0, maximum=2, step=0.05, advanced=True),
    FieldSpec("moments.speech_model", _K.STR, advanced=True),
    FieldSpec(
        "moments.comments_limit",
        _K.INT,
        minimum=50,
        maximum=2000,
        step=50,
        unit="comments",
        advanced=True,
    ),
    FieldSpec("moments.loudness_min_db", _K.FLOAT, minimum=3, maximum=20, step=0.5, unit="dB"),
    FieldSpec(
        "moments.loudness_min_s", _K.FLOAT, minimum=1, maximum=10, step=0.5, unit="s", advanced=True
    ),
    FieldSpec(
        "moments.heatmap_min_value", _K.FLOAT, minimum=0, maximum=1, step=0.05, advanced=True
    ),
    FieldSpec(
        "moments.heatmap_prominence", _K.FLOAT, minimum=0, maximum=1, step=0.05, advanced=True
    ),
    FieldSpec("moments.region_padding_s", _K.FLOAT, minimum=5, maximum=80, step=5, unit="s"),
    FieldSpec("moments.max_region_s", _K.FLOAT, minimum=30, maximum=180, step=10, unit="s"),
    FieldSpec("moments.min_gap_s", _K.FLOAT, minimum=10, maximum=300, step=10, unit="s"),
    FieldSpec("moments.merge_gap_s", _K.FLOAT, minimum=0, maximum=60, step=5, unit="s"),
    FieldSpec("moments.skip_edges_pct", _K.FLOAT, minimum=0, maximum=20, step=0.5, unit="%"),
    FieldSpec("moments.max_regions", _K.INT, minimum=0, maximum=30, step=1, unit="regions"),
    FieldSpec(
        "moments.loudness_only_max",
        _K.INT,
        minimum=0,
        maximum=20,
        step=1,
        unit="regions",
        advanced=True,
    ),
    FieldSpec("moments.ai_trim", _K.BOOL),
    FieldSpec("moments.clip_min_s", _K.FLOAT, minimum=5, maximum=60, step=1, unit="s"),
    FieldSpec("moments.clip_max_s", _K.FLOAT, minimum=15, maximum=120, step=5, unit="s"),
    FieldSpec(
        "moments.analysis_height",
        _K.INT,
        minimum=144,
        maximum=1080,
        step=12,
        unit="px",
        advanced=True,
    ),
    FieldSpec(
        "moments.download_workers",
        _K.INT,
        minimum=1,
        maximum=4,
        step=1,
        unit="at once",
        advanced=True,
    ),
    # Notifications.
    # Storage: read by every cleanup and before every scan.
    FieldSpec("storage.max_gb", _K.INT, minimum=0, maximum=100_000, step=5, unit="GB"),
    FieldSpec("storage.keep_days", _K.INT, minimum=0, maximum=3650, step=1, unit="days"),
    FieldSpec("notifications.telegram_enabled", _K.BOOL),
    FieldSpec("notifications.telegram_chat_id", _K.STR, max_length=40, pattern=r"-?\d*|@\w+"),
)
SCHEMA: tuple[FieldSpec, ...] = _CORE + VIDEO_FIELDS

SECTIONS: tuple[str, ...] = (
    "detection",
    "ai",
    "render",
    "publishing",
    "discovery",
    "videos",
    "live",
    "moments",
    "notifications",
)
FIELDS: Mapping[str, FieldSpec] = MappingProxyType({spec.path: spec for spec in SCHEMA})
