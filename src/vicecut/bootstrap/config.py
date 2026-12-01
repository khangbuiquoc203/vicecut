"""Typed configuration loaded from TOML. Secrets are referenced by environment-variable name."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from vicecut.domain.errors import ConfigError
from vicecut.domain.scoring import DEFAULT_HYPE_TERMS, ScoringConfig
from vicecut.domain.spike import SpikeConfig
from vicecut.domain.topics import (
    DEFAULT_BASE_HASHTAGS,
    DEFAULT_CREDIT,
    DEFAULT_DISCOVERY_QUERIES,
    DEFAULT_GAME_VOCABULARY,
)


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AppSection(_Section):
    data_dir: Path = Path("data")
    log_level: str = "INFO"
    ffmpeg_dir: str = ""  # a folder with ffmpeg + ffprobe to use instead of the PATH's (GPU builds)


class ChannelEntry(_Section):
    handle: str
    name: str
    channel_id: str = ""


class DiscoverySection(_Section):
    enabled: bool = True
    queries: list[str] = Field(default_factory=lambda: list(DEFAULT_DISCOVERY_QUERIES))
    min_viewers: int = 300
    max_results_per_query: int = 15
    require_vietnamese: bool = True
    blocked_channel_ids: list[str] = Field(default_factory=list)


class LiveSection(_Section):
    max_sessions: int = 4
    poll_interval_s: int = 120
    segment_s: int = 10
    retention_s: int = 900
    latency_s: float = 0.0


class SpikeSection(_Section):
    burst_window_s: float = 5.0
    baseline_window_s: float = 300.0
    warmup_s: float = 60.0
    ratio_small_channel: float = 3.0
    ratio_large_channel: float = 1.8
    min_burst_rate: float = 0.8
    debounce_s: float = 45.0
    pre_roll_s: float = 30.0
    post_roll_s: float = 15.0

    def to_domain(self) -> SpikeConfig:
        return SpikeConfig(**self.model_dump())


class ScoringSection(_Section):
    hype_terms: list[str] = Field(default_factory=lambda: list(DEFAULT_HYPE_TERMS))
    min_chat_score: float = 0.45
    sample_size: int = 40

    def to_domain(self) -> ScoringConfig:
        return ScoringConfig(
            hype_terms=tuple(self.hype_terms),
            min_chat_score=self.min_chat_score,
            sample_size=self.sample_size,
        )


class JudgeSection(_Section):
    provider: Literal["llm", "heuristic"] = "llm"
    base_url: str = "http://localhost:11434/v1"
    model: str = "qwen2.5:7b-instruct"
    api_key_env: str = "VICECUT_LLM_API_KEY"
    timeout_s: float = 120.0
    min_viral_score: int = 6


class TranscribeSection(_Section):
    enabled: bool = True
    model: str = "small"
    device: str = "auto"
    compute_type: str = "int8"
    language: str = "vi"
    vocabulary: list[str] = Field(default_factory=lambda: list(DEFAULT_GAME_VOCABULARY))
    # Extra recognisers whose text helps the AI reviewer fix words (ensemble); costs time + VRAM.
    secondary_models: list[str] = Field(default_factory=list)
    # Demucs voice isolation (pip install -e ".[quality]"):
    #   "alternative" = also transcribe the isolated voice and give it to the AI reviewer
    #                   (recommended: game NPC dialogue gets louder on the stem, so it is not
    #                   trusted as the primary text); "primary" = recognise only the stem.
    vocal_isolation: Literal["off", "primary", "alternative"] = "off"
    separator_model: str = "htdemucs_ft"


# Heavy swearing and slurs never go into the big on-screen title (light words a streamer said
# may stay in a quote; the profanity filter still masks them).
DEFAULT_HOOK_BANNED_TERMS = ["địt", "lồn", "cặc", "buồi", "đĩ", "đụ má", "con đĩ", "mọi rợ"]
_ASS_COLOUR = r"^&H[0-9A-Fa-f]{8}$"


class HookSection(_Section):
    strategy: Literal["auto", "quote_first", "creative"] = "auto"
    candidates: int = Field(default=6, ge=2, le=10)  # half QUOTE, half CREATIVE
    max_chars: int = Field(default=55, ge=20, le=90)
    generate_temperature: float = Field(default=0.8, ge=0, le=2)
    select_temperature: float = Field(default=0.2, ge=0, le=2)
    banned_terms: list[str] = Field(default_factory=lambda: list(DEFAULT_HOOK_BANNED_TERMS))
    min_quote_similarity: float = Field(default=0.8, ge=0.5, le=1.0)
    model: str = ""  # empty → the [judge] model
    prompt_dir: str = ""  # folder with hook_generate.txt / hook_select.txt overriding the bundled


class SubtitlesSection(_Section):
    ai_review: bool = True  # LLM fixes recognition errors + splits lines by meaning (judge model)
    censor: bool = True  # mask profanity ("đ**") in subtitles, hook and caption
    extra_profanity: list[str] = Field(default_factory=list)
    model: str = ""  # LLM for subtitle review; empty → same as [judge] model


class RenderSection(_Section):
    layout: Literal["auto", "facecam_stack", "center_crop", "blur_background"] = "auto"
    font: str = "Noto Sans"
    font_size: int = 76
    hook_font_size: int = 84
    uppercase: bool = False
    word_grouping: bool = True
    max_line_chars: int = 22
    fonts_dir: str = ""  # folder with .ttf/.otf used by the subtitles (e.g. "assets/fonts")
    hook_s: float = 2.5  # minimum time the hook stays up
    hook_max_s: float = 4.0
    hook_chars_per_s: float = 15.0  # longer hooks stay up longer, up to hook_max_s
    primary_colour: str = Field(default="&H00FFFFFF", pattern=_ASS_COLOUR)  # ASS &HAABBGGRR
    highlight_colour: str = Field(default="&H0000FFFF", pattern=_ASS_COLOUR)
    max_duration_s: float = 60.0
    crf: int = 20
    preset: str = "veryfast"
    credit_template: str = DEFAULT_CREDIT


class PublishSection(_Section):
    mode: Literal["dry_run", "browser", "official"] = "dry_run"
    accounts: list[str] = Field(default_factory=lambda: ["main"])
    max_per_day: int = 6
    min_spacing_min: int = 90
    hold_auto_discovered: bool = True
    publish_interval_s: int = 60
    caption_template: str = "{caption}\n{hashtags}\n🎥 Nguồn: {streamer}"
    base_hashtags: list[str] = Field(default_factory=lambda: list(DEFAULT_BASE_HASHTAGS))


class BrowserSection(_Section):
    headless: bool = False
    locale: str = "vi-VN"
    upload_timeout_s: float = 300.0
    post_timeout_s: float = 120.0
    selectors: dict[str, str] = Field(default_factory=dict)


class OfficialSection(_Section):
    client_key_env: str = "TIKTOK_CLIENT_KEY"
    client_secret_env: str = "TIKTOK_CLIENT_SECRET"  # noqa: S105 - env var name
    redirect_uri: str = "http://localhost:8765/callback"
    post_mode: Literal["direct", "inbox"] = "direct"
    privacy_level: str = "PUBLIC_TO_EVERYONE"


class TelegramSection(_Section):
    enabled: bool = False
    bot_token_env: str = "TELEGRAM_BOT_TOKEN"  # noqa: S105 - env var name
    chat_id: str = ""


class Config(_Section):
    app: AppSection = Field(default_factory=AppSection)
    watchlist: list[ChannelEntry] = Field(default_factory=list)
    discovery: DiscoverySection = Field(default_factory=DiscoverySection)
    live: LiveSection = Field(default_factory=LiveSection)
    spike: SpikeSection = Field(default_factory=SpikeSection)
    scoring: ScoringSection = Field(default_factory=ScoringSection)
    judge: JudgeSection = Field(default_factory=JudgeSection)
    transcribe: TranscribeSection = Field(default_factory=TranscribeSection)
    render: RenderSection = Field(default_factory=RenderSection)
    subtitles: SubtitlesSection = Field(default_factory=SubtitlesSection)
    hook: HookSection = Field(default_factory=HookSection)
    publish: PublishSection = Field(default_factory=PublishSection)
    tiktok_browser: BrowserSection = Field(default_factory=BrowserSection)
    tiktok_official: OfficialSection = Field(default_factory=OfficialSection)
    telegram: TelegramSection = Field(default_factory=TelegramSection)


def load_config(path: Path) -> Config:
    if not path.exists():
        raise ConfigError(f"config file not found: {path} (run: vicecut init)")
    try:
        return Config.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))
    except (tomllib.TOMLDecodeError, ValidationError) as exc:
        raise ConfigError(f"invalid config {path}: {exc}") from exc


def secret(env_name: str) -> str:
    """Read a required secret from the environment; never from the config file itself."""
    value = optional_secret(env_name)
    if not value:
        raise ConfigError(f"environment variable {env_name} is not set")
    return value


def optional_secret(env_name: str) -> str:
    return os.environ.get(env_name, "")
