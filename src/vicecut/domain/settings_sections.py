"""The sections of ``AppSettings``: one flat frozen value object per Settings tab.

Each field is addressed as ``<section>.<field>`` (API, schema, validation errors, diff). Defaults
equal what ``config.toml`` used before settings moved into the database. Choice-like fields are
plain strings checked against ``settings_schema`` so the codec stays generic. Audience-facing text
(hype terms, search queries, templates, hashtags, banned words) is Vietnamese on purpose.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

from vicecut.domain.clip_trim import TrimLimits
from vicecut.domain.heatmap import HeatmapConfig
from vicecut.domain.loudness import LoudnessConfig
from vicecut.domain.regions import RegionConfig
from vicecut.domain.scoring import DEFAULT_HYPE_TERMS, ScoringConfig
from vicecut.domain.signals import SourceName
from vicecut.domain.spike import SpikeConfig
from vicecut.domain.topics import (
    DEFAULT_BASE_HASHTAGS,
    DEFAULT_CREDIT,
    DEFAULT_DISCOVERY_QUERIES,
    DEFAULT_GAME_VOCABULARY,
)


class JudgeProvider(StrEnum):
    LLM = "llm"
    HEURISTIC = "heuristic"


class PublishMode(StrEnum):
    DRY_RUN = "dry_run"
    BROWSER = "browser"
    OFFICIAL = "official"


# Heavy swearing and slurs never go into the big on-screen title.
DEFAULT_HOOK_BANNED_TERMS = ("địt", "lồn", "cặc", "buồi", "đĩ", "đụ má", "con đĩ", "mọi rợ")


@dataclass(frozen=True, slots=True)
class DetectionSettings:
    ratio_small_channel: float = 3.0
    ratio_large_channel: float = 1.8
    min_burst_rate: float = 0.8
    debounce_s: float = 45.0
    burst_window_s: float = 5.0
    baseline_window_s: float = 300.0
    warmup_s: float = 60.0
    pre_roll_s: float = 30.0
    post_roll_s: float = 15.0
    min_chat_score: float = 0.45
    sample_size: int = 40
    hype_terms: tuple[str, ...] = DEFAULT_HYPE_TERMS

    def spike_config(self) -> SpikeConfig:
        return SpikeConfig(
            burst_window_s=self.burst_window_s,
            baseline_window_s=self.baseline_window_s,
            warmup_s=self.warmup_s,
            ratio_small_channel=self.ratio_small_channel,
            ratio_large_channel=self.ratio_large_channel,
            min_burst_rate=self.min_burst_rate,
            debounce_s=self.debounce_s,
            pre_roll_s=self.pre_roll_s,
            post_roll_s=self.post_roll_s,
        )

    def scoring_config(self) -> ScoringConfig:
        return ScoringConfig(
            hype_terms=self.hype_terms,
            min_chat_score=self.min_chat_score,
            sample_size=self.sample_size,
        )


@dataclass(frozen=True, slots=True)
class AiSettings:
    transcribe_enabled: bool = True
    whisper_model: str = "small"
    whisper_device: str = "auto"
    whisper_compute_type: str = "int8"
    language: str = "vi"
    vocabulary: tuple[str, ...] = DEFAULT_GAME_VOCABULARY
    secondary_models: tuple[str, ...] = ()
    vocal_isolation: str = "off"
    judge_provider: str = "llm"
    llm_base_url: str = "http://localhost:11434/v1"
    llm_model: str = "qwen2.5:7b-instruct"
    llm_timeout_s: float = 120.0
    min_viral_score: int = 6
    hook_strategy: str = "auto"
    hook_candidates: int = 6
    hook_max_chars: int = 55
    hook_generate_temperature: float = 0.8
    hook_select_temperature: float = 0.2
    hook_banned_terms: tuple[str, ...] = DEFAULT_HOOK_BANNED_TERMS
    hook_min_quote_similarity: float = 0.8
    hook_model: str = ""  # empty = the judge model
    subtitle_ai_review: bool = True
    subtitle_censor: bool = True
    subtitle_extra_profanity: tuple[str, ...] = ()
    subtitle_model: str = ""  # empty = the judge model
    # Sees the frames: drops clips of another game and tells the hook writer what is on screen.
    vision_model: str = "gemma3:12b"  # empty = no picture check
    # Requests sent to the AI server at once: Ollama serves them together (4 at once: 2.3× the
    # throughput of one after another, measured 2026-11-29).
    llm_parallel: int = 4


@dataclass(frozen=True, slots=True)
class RenderSettings:
    layout: str = "auto"  # auto = webcam panel when the video has a webcam overlay, else blur
    font: str = "Noto Sans"
    font_size: int = 76
    hook_font_size: int = 84
    uppercase: bool = False
    word_grouping: bool = True
    max_line_chars: int = 22
    hook_s: float = 2.5
    hook_max_s: float = 4.0
    hook_chars_per_s: float = 15.0
    primary_colour: str = "&H00FFFFFF"  # ASS &HAABBGGRR
    highlight_colour: str = "&H0000FFFF"
    max_duration_s: float = 60.0
    crf: int = 20
    preset: str = "veryfast"
    credit_template: str = DEFAULT_CREDIT


@dataclass(frozen=True, slots=True)
class PublishingSettings:
    """TikTok accounts are managed separately (config.toml for now, the Accounts page later)."""

    mode: str = "dry_run"
    paused: bool = False  # approved clips wait in the queue; nothing is posted
    max_per_day: int = 6
    min_spacing_min: int = 90
    hold_auto_discovered: bool = True
    publish_interval_s: int = 60
    caption_template: str = "{caption}\n{hashtags}\n🎥 Nguồn: {streamer}"
    base_hashtags: tuple[str, ...] = DEFAULT_BASE_HASHTAGS


@dataclass(frozen=True, slots=True)
class DiscoverySettings:
    enabled: bool = True
    queries: tuple[str, ...] = DEFAULT_DISCOVERY_QUERIES
    min_viewers: int = 300
    max_results_per_query: int = 15
    require_vietnamese: bool = True


@dataclass(frozen=True, slots=True)
class LiveSettings:
    """Live sessions and the recording ring buffer."""

    enabled: bool = False  # off: only finished videos are scanned (ADR 0011)
    max_sessions: int = 4
    poll_interval_s: int = 120
    segment_s: int = 10
    retention_s: int = 900
    latency_s: float = 0.0


@dataclass(frozen=True, slots=True)
class MomentsSettings:
    """How a past video (VOD) is searched for moments: which signals, how much each counts, and the
    shape of the regions downloaded for the AI. Read at the start of each scan."""

    use_chat: bool = True
    use_comments: bool = True
    use_heatmap: bool = True
    use_loudness: bool = True
    use_speech: bool = True  # videos without a chat replay only (ADR 0012)
    weight_chat: float = 1.0
    weight_comments: float = 0.8
    weight_heatmap: float = 0.7
    weight_loudness: float = 0.5
    weight_speech: float = 0.9
    speech_model: str = "large-v3-turbo"  # the fast Whisper model the whole video is read with
    comments_limit: int = 500
    loudness_min_db: float = 6.0
    loudness_min_s: float = 2.0
    heatmap_min_value: float = 0.5
    heatmap_prominence: float = 0.15
    region_padding_s: float = 20.0
    max_region_s: float = 120.0
    min_gap_s: float = 30.0
    merge_gap_s: float = 15.0
    skip_edges_pct: float = 2.0
    max_regions: int = 0  # 0 = one and a half times the number of clips asked for
    loudness_only_max: int = 0  # 0 = as many as the clips asked for
    ai_trim: bool = True
    clip_min_s: float = 30.0  # the owner aims for 30-45 s clips
    clip_max_s: float = 45.0
    analysis_height: int = 480  # regions are analysed at this height; the chosen clips at full
    download_workers: int = 2  # regions downloaded at the same time

    def weights(self) -> dict[SourceName, float]:
        """A source that is switched off has weight 0."""
        return {
            SourceName.CHAT: self.weight_chat if self.use_chat else 0.0,
            SourceName.COMMENTS: self.weight_comments if self.use_comments else 0.0,
            SourceName.HEATMAP: self.weight_heatmap if self.use_heatmap else 0.0,
            SourceName.LOUDNESS: self.weight_loudness if self.use_loudness else 0.0,
            SourceName.SPEECH: self.weight_speech if self.use_speech else 0.0,
        }

    def region_config(self, max_clips: int) -> RegionConfig:
        return RegionConfig(
            padding_s=self.region_padding_s,
            max_region_s=self.max_region_s,
            min_gap_s=self.min_gap_s,
            merge_gap_s=self.merge_gap_s,
            skip_edges_pct=self.skip_edges_pct,
            max_regions=self.max_regions or max(math.ceil(max_clips * 1.5), max_clips),
            loudness_only_max=self.loudness_only_max or max_clips,
            weights=self.weights(),
        )

    def heatmap_config(self) -> HeatmapConfig:
        return HeatmapConfig(self.heatmap_min_value, self.heatmap_prominence)

    def loudness_config(self) -> LoudnessConfig:
        return LoudnessConfig(
            min_over_baseline_db=self.loudness_min_db, min_duration_s=self.loudness_min_s
        )

    def trim_limits(self, pre_roll_s: float, post_roll_s: float) -> TrimLimits:
        return TrimLimits(self.clip_min_s, self.clip_max_s, pre_roll_s, post_roll_s)


@dataclass(frozen=True, slots=True)
class StorageSettings:
    """The data folder's limit and how long finished clips keep their files (0 = no limit)."""

    max_gb: int = 50
    keep_days: int = 30


@dataclass(frozen=True, slots=True)
class NotificationSettings:
    """The Telegram bot token is a secret (SecretVault / environment), never stored here."""

    telegram_enabled: bool = False
    telegram_chat_id: str = ""
