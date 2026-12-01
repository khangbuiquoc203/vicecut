"""User settings (stored in the DB, edited on the web) and detection sensitivity presets.

Infrastructure (``data_dir``, bind address, log level, env-var names, TikTok accounts) stays in
``config.toml``. ``AppSettings`` validates every field against ``settings_schema`` plus the
cross-field rules below and reports all problems at once (``InvalidSettingsError.errors``).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, fields, replace
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING

from vicecut.domain.errors import VersionConflictError
from vicecut.domain.models import MAX_WINDOW_SECONDS
from vicecut.domain.settings_fields import SCHEMA
from vicecut.domain.settings_sections import (
    AiSettings,
    DetectionSettings,
    DiscoverySettings,
    LiveSettings,
    MomentsSettings,
    NotificationSettings,
    PublishingSettings,
    RenderSettings,
    StorageSettings,
)
from vicecut.domain.settings_validation import InvalidSettingsError, SettingError, field_errors
from vicecut.domain.settings_videos import VideoSearchSettings

if TYPE_CHECKING:
    from _typeshed import DataclassInstance

MINUTES_PER_DAY = 1440


def with_values[T: DataclassInstance](obj: T, values: Mapping[str, object]) -> T:
    """``dataclasses.replace`` for values only known at run time (validated by the caller)."""
    return replace(obj, **values)


class StaleSettingsError(VersionConflictError):
    """The settings changed since the caller read them (optimistic lock: version mismatch)."""


class SensitivityPreset(StrEnum):
    CAUTIOUS = "cautious"
    BALANCED = "balanced"
    AGGRESSIVE = "aggressive"
    CUSTOM = "custom"  # knobs edited by hand: matches no preset


PRESET_FIELDS = ("ratio_small_channel", "ratio_large_channel", "min_burst_rate", "debounce_s")
PRESET_FIELDS_WITH_SCORE = (*PRESET_FIELDS, "min_chat_score")
_BALANCED = DetectionSettings()
PRESETS: Mapping[SensitivityPreset, Mapping[str, float]] = MappingProxyType(
    {
        SensitivityPreset.CAUTIOUS: MappingProxyType(
            dict(zip(PRESET_FIELDS_WITH_SCORE, (3.6, 2.2, 1.0, 60.0, 0.55), strict=True))
        ),
        SensitivityPreset.BALANCED: MappingProxyType(
            {f: getattr(_BALANCED, f) for f in PRESET_FIELDS_WITH_SCORE}
        ),
        SensitivityPreset.AGGRESSIVE: MappingProxyType(
            dict(zip(PRESET_FIELDS_WITH_SCORE, (2.4, 1.5, 0.6, 30.0, 0.35), strict=True))
        ),
    }
)


def preset_of(detection: DetectionSettings) -> SensitivityPreset:
    """The preset whose knobs ``detection`` has, else ``CUSTOM`` (Strategy table above)."""
    for preset, values in PRESETS.items():
        if all(getattr(detection, name) == value for name, value in values.items()):
            return preset
    return SensitivityPreset.CUSTOM


@dataclass(frozen=True, slots=True)
class AppSettings:
    """All user settings. ``version`` increases on every save (optimistic locking)."""

    version: int = 1
    detection: DetectionSettings = field(default_factory=DetectionSettings)
    ai: AiSettings = field(default_factory=AiSettings)
    render: RenderSettings = field(default_factory=RenderSettings)
    publishing: PublishingSettings = field(default_factory=PublishingSettings)
    discovery: DiscoverySettings = field(default_factory=DiscoverySettings)
    videos: VideoSearchSettings = field(default_factory=VideoSearchSettings)
    live: LiveSettings = field(default_factory=LiveSettings)
    moments: MomentsSettings = field(default_factory=MomentsSettings)
    notifications: NotificationSettings = field(default_factory=NotificationSettings)
    storage: StorageSettings = field(default_factory=StorageSettings)

    def __post_init__(self) -> None:
        errors = settings_errors(self)
        if errors:
            raise InvalidSettingsError(errors)

    @property
    def preset(self) -> SensitivityPreset:
        return preset_of(self.detection)

    def section(self, name: str) -> object:
        return getattr(self, name)

    def with_preset(self, preset: SensitivityPreset) -> AppSettings:
        if preset is SensitivityPreset.CUSTOM:
            return self
        return replace(self, detection=with_values(self.detection, PRESETS[preset]))

    def with_version(self, version: int) -> AppSettings:
        return replace(self, version=version)


def section_names() -> tuple[str, ...]:
    return tuple(f.name for f in fields(AppSettings) if f.name != "version")


def settings_errors(settings: AppSettings) -> list[SettingError]:
    errors = [] if settings.version >= 1 else [SettingError("version", "too_small", "must be >= 1")]
    for spec in SCHEMA:
        errors.extend(field_errors(spec, getattr(settings.section(spec.section), spec.name)))
    flagged = {e.path for e in errors}  # one message per field: its own problem first
    return errors + [e for e in _cross_errors(settings) if e.path not in flagged]


def _cross_errors(s: AppSettings) -> list[SettingError]:
    d, window = s.detection, s.detection.pre_roll_s + s.detection.post_roll_s
    rules = (
        (window <= MAX_WINDOW_SECONDS, "detection.post_roll_s", "window_too_long",
         f"pre-roll + post-roll must be at most {MAX_WINDOW_SECONDS:g} s"),
        (window > 0, "detection.post_roll_s", "window_empty", "the clip window must not be empty"),
        (d.ratio_large_channel <= d.ratio_small_channel, "detection.ratio_large_channel",
         "ratio_order", "must not exceed the small-channel ratio"),
        (d.burst_window_s < d.baseline_window_s, "detection.burst_window_s", "window_order",
         "must be shorter than the baseline window"),
        (s.publishing.min_spacing_min * s.publishing.max_per_day <= MINUTES_PER_DAY,
         "publishing.min_spacing_min", "spacing_exceeds_day",
         "spacing × posts per day must fit in 24 hours (1440 min)"),
        ("{caption}" in s.publishing.caption_template, "publishing.caption_template",
         "missing_placeholder", "must contain {caption}"),
        (s.render.hook_s <= s.render.hook_max_s, "render.hook_s", "hook_order",
         "must not exceed the maximum hook time"),
        (s.live.retention_s >= window, "live.retention_s", "buffer_too_short",
         "the live buffer must hold a whole clip (pre-roll + post-roll)"),
        (s.moments.clip_min_s <= s.moments.clip_max_s, "moments.clip_min_s", "clip_length_order",
         "must not exceed the maximum clip length"),
        (not s.notifications.telegram_enabled or bool(s.notifications.telegram_chat_id.strip()),
         "notifications.telegram_chat_id", "required", "is required when Telegram is on"),
    )  # fmt: skip
    return [SettingError(path, code, message) for ok, path, code, message in rules if not ok]
