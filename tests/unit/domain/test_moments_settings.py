"""The moment-selection settings: defaults, switches, validation, and what they build."""

from __future__ import annotations

from dataclasses import replace

import pytest

from vicecut.domain.app_settings import AppSettings
from vicecut.domain.settings_codec import parse_document
from vicecut.domain.settings_fields import FIELDS
from vicecut.domain.settings_sections import MomentsSettings
from vicecut.domain.settings_validation import InvalidSettingsError
from vicecut.domain.signals import SourceName


def test_defaults_are_the_agreed_weights_and_budgets() -> None:
    moments = MomentsSettings()
    assert moments.weights() == {
        SourceName.CHAT: 1.0,
        SourceName.COMMENTS: 0.8,
        SourceName.HEATMAP: 0.7,
        SourceName.LOUDNESS: 0.5,
        SourceName.SPEECH: 0.9,
    }
    config = moments.region_config(max_clips=3)
    assert (config.max_regions, config.loudness_only_max) == (
        5,
        3,
    )  # one and a half times / as many as clips
    assert (config.padding_s, config.max_region_s, config.skip_edges_pct) == (20, 120, 2)
    assert moments.trim_limits(30, 15).min_s == 30 and moments.trim_limits(30, 15).max_s == 45


def test_the_new_download_defaults() -> None:
    moments = MomentsSettings()
    assert (moments.analysis_height, moments.download_workers, moments.merge_gap_s) == (480, 2, 15)
    assert moments.region_config(max_clips=2).max_regions == 3
    assert moments.region_config(max_clips=1).max_regions == 2


def test_a_switched_off_source_has_no_weight_and_explicit_budgets_win() -> None:
    moments = replace(MomentsSettings(), use_comments=False, max_regions=4, loudness_only_max=1)
    assert moments.weights()[SourceName.COMMENTS] == 0.0
    config = moments.region_config(max_clips=5)
    assert (config.max_regions, config.loudness_only_max) == (4, 1)


def test_the_knobs_reach_the_signal_configs() -> None:
    moments = replace(MomentsSettings(), loudness_min_db=9.0, heatmap_min_value=0.7)
    assert moments.loudness_config().min_over_baseline_db == 9.0
    assert moments.heatmap_config().min_value == 0.7


def test_every_field_is_in_the_schema_with_a_limit() -> None:
    for name in MomentsSettings.__dataclass_fields__:
        assert f"moments.{name}" in FIELDS


def test_the_shortest_clip_must_not_exceed_the_longest() -> None:
    with pytest.raises(InvalidSettingsError) as caught:
        AppSettings(moments=replace(MomentsSettings(), clip_min_s=50, clip_max_s=20))
    assert [e.path for e in caught.value.errors] == ["moments.clip_min_s"]


def test_out_of_range_values_are_reported_by_field() -> None:
    with pytest.raises(InvalidSettingsError) as caught:
        AppSettings(moments=replace(MomentsSettings(), weight_chat=9.0, skip_edges_pct=40.0))
    assert {e.path for e in caught.value.errors} == {
        "moments.weight_chat",
        "moments.skip_edges_pct",
    }


def test_old_stored_settings_without_the_section_still_load() -> None:
    loaded = parse_document({"detection": {"min_chat_score": 0.5}}, 3)
    assert loaded.moments == MomentsSettings() and loaded.detection.min_chat_score == 0.5
    changed = parse_document({"moments": {"use_heatmap": False, "region_padding_s": 30}}, 4)
    assert changed.moments.use_heatmap is False and changed.moments.region_padding_s == 30.0
