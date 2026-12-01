"""``config.toml`` → ``AppSettings`` (the CLI's settings, and Studio's first-run import).

A value outside the limits Studio enforces is replaced by its default (and logged) instead of
stopping the app, so an old config.toml never prevents starting.
"""

from __future__ import annotations

import logging

from vicecut.bootstrap.config import Config
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.settings_codec import Document, JsonValue, parse_document
from vicecut.domain.settings_validation import InvalidSettingsError

log = logging.getLogger(__name__)


def settings_from_config(config: Config) -> AppSettings:
    document = config_document(config)
    try:
        return parse_document(document, 1)
    except InvalidSettingsError as exc:
        bad = {e.path for e in exc.errors}
        log.warning(
            "config.toml values replaced by defaults (out of range): %s", ", ".join(sorted(bad))
        )
        for path in bad:
            section, _, name = path.partition(".")
            document.get(section, {}).pop(name, None)
        return parse_document(document, 1)


def config_document(c: Config) -> Document:
    spike, scoring, judge, tr = c.spike, c.scoring, c.judge, c.transcribe
    hook, subs, render, pub, disc, live = (
        c.hook,
        c.subtitles,
        c.render,
        c.publish,
        c.discovery,
        c.live,
    )
    return {
        "detection": {
            **_fields(spike, ("ratio_small_channel", "ratio_large_channel", "min_burst_rate",
                              "debounce_s", "burst_window_s", "baseline_window_s", "warmup_s",
                              "pre_roll_s", "post_roll_s")),
            "min_chat_score": scoring.min_chat_score,
            "sample_size": scoring.sample_size,
            "hype_terms": list(scoring.hype_terms),
        },
        "ai": {
            "transcribe_enabled": tr.enabled, "whisper_model": tr.model,
            "whisper_device": tr.device, "whisper_compute_type": tr.compute_type,
            "language": tr.language, "vocabulary": list(tr.vocabulary),
            "secondary_models": list(tr.secondary_models), "vocal_isolation": tr.vocal_isolation,
            "judge_provider": judge.provider, "llm_base_url": judge.base_url,
            "llm_model": judge.model, "llm_timeout_s": judge.timeout_s,
            "min_viral_score": judge.min_viral_score,
            "hook_strategy": hook.strategy, "hook_candidates": hook.candidates,
            "hook_max_chars": hook.max_chars,
            "hook_generate_temperature": hook.generate_temperature,
            "hook_select_temperature": hook.select_temperature,
            "hook_banned_terms": list(hook.banned_terms),
            "hook_min_quote_similarity": hook.min_quote_similarity, "hook_model": hook.model,
            "subtitle_ai_review": subs.ai_review, "subtitle_censor": subs.censor,
            "subtitle_extra_profanity": list(subs.extra_profanity), "subtitle_model": subs.model,
        },
        "render": {
            **_fields(render, ("layout", "font", "font_size", "hook_font_size", "uppercase",
                               "word_grouping", "max_line_chars", "hook_s", "hook_max_s",
                               "hook_chars_per_s", "primary_colour", "highlight_colour",
                               "max_duration_s", "crf", "preset", "credit_template")),
        },
        "publishing": {
            **_fields(pub, ("mode", "max_per_day", "min_spacing_min", "hold_auto_discovered",
                            "publish_interval_s", "caption_template")),
            "base_hashtags": list(pub.base_hashtags),
        },
        "discovery": {
            **_fields(disc, ("enabled", "min_viewers", "max_results_per_query",
                             "require_vietnamese")),
            "queries": list(disc.queries),
        },
        "live": _fields(live, ("max_sessions", "poll_interval_s", "segment_s", "retention_s",
                               "latency_s")),
        "notifications": {
            "telegram_enabled": c.telegram.enabled, "telegram_chat_id": c.telegram.chat_id,
        },
    }  # fmt: skip


def _fields(section: object, names: tuple[str, ...]) -> dict[str, JsonValue]:
    values: dict[str, JsonValue] = {name: getattr(section, name) for name in names}
    return values
