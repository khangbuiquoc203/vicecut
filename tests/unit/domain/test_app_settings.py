"""AppSettings: schema-driven validation (all errors + paths), cross rules, presets, codec, diff."""

from __future__ import annotations

from dataclasses import fields, replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vicecut.domain.app_settings import (
    PRESETS,
    AppSettings,
    SensitivityPreset,
    preset_of,
    section_names,
)
from vicecut.domain.settings_changes import SecretName, diff, highest_apply, missing_secret_errors
from vicecut.domain.settings_codec import merge_patch, parse_document, to_document
from vicecut.domain.settings_fields import FIELDS, SCHEMA
from vicecut.domain.settings_schema import ApplyLevel, FieldKind, FieldSpec
from vicecut.domain.settings_sections import DetectionSettings
from vicecut.domain.settings_validation import InvalidSettingsError
from vicecut.domain.spike import SpikeConfig

NUMERIC = [s for s in SCHEMA if s.kind in (FieldKind.INT, FieldKind.FLOAT)]


def errors_of(document: dict[str, dict[str, object]]) -> dict[str, str]:
    with pytest.raises(InvalidSettingsError) as caught:
        parse_document(document, 1)
    return {e.path: e.code for e in caught.value.errors}


def patched(section: str, **values: object) -> dict[str, dict[str, object]]:
    return merge_patch(to_document(AppSettings()), {section: values})


class TestSchema:
    def test_schema_and_sections_describe_the_same_fields(self) -> None:
        settings = AppSettings()
        declared = {
            f"{name}.{f.name}" for name in section_names() for f in fields(settings.section(name))
        }
        assert declared == set(FIELDS)

    def test_defaults_are_valid_and_safe(self) -> None:
        settings = AppSettings()
        assert settings.publishing.mode == "dry_run" and settings.version == 1
        assert settings.detection.spike_config() == SpikeConfig()
        assert settings.preset is SensitivityPreset.BALANCED
        assert settings.detection.scoring_config().min_chat_score == 0.45
        assert settings.with_version(5).version == 5

    def test_apply_levels(self) -> None:
        assert FIELDS["ai.min_viral_score"].apply is ApplyLevel.IMMEDIATE
        assert FIELDS["detection.ratio_small_channel"].apply is ApplyLevel.NEW_SESSIONS
        assert FIELDS["live.segment_s"].apply is ApplyLevel.ENGINE_RESTART
        assert ApplyLevel.ENGINE_RESTART.label == "engine_restart"
        assert FIELDS["discovery.queries"].content_vi


class TestFieldValidation:
    @pytest.mark.parametrize("field", NUMERIC, ids=lambda s: s.path)
    def test_numbers_outside_their_range_are_reported_with_the_path(self, field: FieldSpec) -> None:
        if field.minimum is not None:
            assert (
                errors_of(patched(field.section, **{field.name: field.minimum - 1}))[field.path]
                == "too_small"
            )
        if field.maximum is not None:
            assert (
                errors_of(patched(field.section, **{field.name: field.maximum + 1}))[field.path]
                == "too_large"
            )

    def test_every_problem_is_reported_at_once(self) -> None:
        document = patched("ai", min_viral_score=11, llm_model=" ", whisper_device="gpu")
        document["render"]["primary_colour"] = "red"
        document["publishing"]["base_hashtags"] = ["#ok", " "]
        assert errors_of(document) == {
            "ai.min_viral_score": "too_large",
            "ai.llm_model": "required",
            "ai.whisper_device": "invalid_choice",
            "render.primary_colour": "invalid_format",
            "publishing.base_hashtags": "blank_item",
        }

    def test_types_lengths_and_counts(self) -> None:
        document = patched("ai", min_viral_score="7", subtitle_censor=1, vocabulary=[1])
        document["live"]["latency_s"] = True
        assert errors_of(document) == dict.fromkeys(
            ("ai.min_viral_score", "ai.subtitle_censor", "ai.vocabulary", "live.latency_s"), "type"
        )
        assert errors_of(patched("render", font="x" * 81)) == {"render.font": "too_long"}
        assert errors_of(patched("ai", secondary_models=["a", "b", "c", "d"])) == {
            "ai.secondary_models": "too_many"
        }
        assert errors_of(patched("ai", hook_banned_terms=["x" * 41])) == {
            "ai.hook_banned_terms": "item_too_long"
        }

    def test_unknown_sections_and_fields(self) -> None:
        with pytest.raises(InvalidSettingsError) as caught:
            merge_patch(to_document(AppSettings()), {"nope": {}, "ai": {"nope": 1}, "live": 3})
        assert {e.path for e in caught.value.errors} == {"nope", "ai.nope", "live"}


class TestCrossRules:
    @pytest.mark.parametrize(
        ("section", "values", "path", "code"),
        [
            (
                "detection",
                {"pre_roll_s": 170, "post_roll_s": 15},
                "detection.post_roll_s",
                "window_too_long",
            ),
            (
                "detection",
                {"pre_roll_s": 0, "post_roll_s": 0},
                "detection.post_roll_s",
                "window_empty",
            ),
            (
                "detection",
                {"ratio_large_channel": 3.5},
                "detection.ratio_large_channel",
                "ratio_order",
            ),
            (
                "detection",
                {"burst_window_s": 40, "baseline_window_s": 30},
                "detection.burst_window_s",
                "window_order",
            ),
            (
                "publishing",
                {"min_spacing_min": 300, "max_per_day": 6},
                "publishing.min_spacing_min",
                "spacing_exceeds_day",
            ),
            (
                "publishing",
                {"caption_template": "{hashtags}"},
                "publishing.caption_template",
                "missing_placeholder",
            ),
            ("render", {"hook_s": 5, "hook_max_s": 4}, "render.hook_s", "hook_order"),
            (
                "notifications",
                {"telegram_enabled": True},
                "notifications.telegram_chat_id",
                "required",
            ),
        ],
    )
    def test_rule(self, section: str, values: dict[str, object], path: str, code: str) -> None:
        document = patched(section, **values)
        assert errors_of(document)[path] == code

    def test_buffer_must_hold_a_clip(self) -> None:
        document = patched("detection", pre_roll_s=120, post_roll_s=50)
        document["live"]["retention_s"] = 150
        assert errors_of(document) == {"live.retention_s": "buffer_too_short"}

    def test_the_whole_day_of_spacing_is_allowed(self) -> None:
        parse_document(patched("publishing", min_spacing_min=240, max_per_day=6), 1)

    def test_secrets_needed_by_settings(self) -> None:
        official = AppSettings(publishing=replace(AppSettings().publishing, mode="official"))
        assert {e.path for e in missing_secret_errors(official, frozenset())} == {"publishing.mode"}
        keys = frozenset({SecretName.TIKTOK_CLIENT_KEY, SecretName.TIKTOK_CLIENT_SECRET})
        assert missing_secret_errors(official, keys) == []
        telegram = parse_document(
            patched("notifications", telegram_enabled=True, telegram_chat_id="-100"), 1
        )
        assert [e.code for e in missing_secret_errors(telegram, frozenset())] == ["missing_secret"]

    def test_version_must_be_positive(self) -> None:
        with pytest.raises(InvalidSettingsError):
            AppSettings(version=0)


class TestPresets:
    def test_editing_a_preset_knob_makes_it_custom(self) -> None:
        settings = AppSettings()
        assert (
            settings.with_preset(SensitivityPreset.AGGRESSIVE).preset
            is SensitivityPreset.AGGRESSIVE
        )
        tweaked = replace(settings.detection, debounce_s=50.0)
        assert preset_of(tweaked) is SensitivityPreset.CUSTOM
        assert settings.with_preset(SensitivityPreset.CUSTOM) is settings

    def test_presets_keep_the_clip_window_and_order_by_strictness(self) -> None:
        cautious, aggressive = (
            AppSettings().with_preset(p).detection
            for p in (SensitivityPreset.CAUTIOUS, SensitivityPreset.AGGRESSIVE)
        )
        assert cautious.pre_roll_s == aggressive.pre_roll_s == DetectionSettings().pre_roll_s
        assert cautious.ratio_small_channel > aggressive.ratio_small_channel
        assert cautious.min_chat_score > aggressive.min_chat_score
        assert set(PRESETS) == set(SensitivityPreset) - {SensitivityPreset.CUSTOM}


class TestCodecAndDiff:
    def test_round_trip_and_defaults_for_missing_fields(self) -> None:
        settings = AppSettings(version=7).with_preset(SensitivityPreset.CAUTIOUS)
        assert parse_document(to_document(settings), 7) == settings
        assert parse_document({}, 3) == AppSettings(version=3)

    def test_diff_lists_changes_with_their_apply_level(self) -> None:
        old = AppSettings()
        new = parse_document(patched("ai", min_viral_score=8) | {"live": {"segment_s": 5}}, 2)
        changes = diff(old, new)
        assert [(c.path, c.old, c.new) for c in changes] == [
            ("ai.min_viral_score", 6, 8),
            ("live.segment_s", 10, 5),
        ]
        assert highest_apply(changes) is ApplyLevel.ENGINE_RESTART
        assert highest_apply(diff(old, old)) is None


@given(
    score=st.integers(0, 10),
    pre=st.floats(0, 120, allow_nan=False),
    post=st.floats(1, 60, allow_nan=False),
    spacing=st.integers(0, 240),
    per_day=st.integers(1, 6),
)
def test_any_valid_document_round_trips(
    score: int, pre: float, post: float, spacing: int, per_day: int
) -> None:
    document = patched("ai", min_viral_score=score)
    document["detection"].update(pre_roll_s=pre, post_roll_s=post)
    document["publishing"].update(min_spacing_min=spacing, max_per_day=per_day)
    settings = parse_document(document, 1)
    assert parse_document(to_document(settings), 1) == settings


@given(window=st.floats(180.5, 340, allow_nan=False))
def test_any_window_over_180_s_is_rejected(window: float) -> None:
    document = patched("detection", pre_roll_s=window / 2, post_roll_s=window / 2)
    assert "detection.post_roll_s" in errors_of(document)
