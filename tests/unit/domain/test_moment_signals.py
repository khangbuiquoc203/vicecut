"""Signals that point at moments: comment timestamps, the heatmap, loudness; regions; clip trim."""

from __future__ import annotations

import json
import random
from itertools import pairwise
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from vicecut.domain.clip_trim import (
    TrimLimits,
    default_trim,
    resolve_trim,
    sentence_spans,
    slice_transcript,
)
from vicecut.domain.comment_signals import CommentText, comment_peaks, parse_timestamps
from vicecut.domain.errors import DomainError
from vicecut.domain.heatmap import HeatmapConfig, heatmap_peaks, smooth
from vicecut.domain.loudness import LoudnessConfig, local_baseline, loudness_peaks
from vicecut.domain.models import Transcript, Word
from vicecut.domain.region_merge import merge_close
from vicecut.domain.regions import Region, RegionConfig, build_regions
from vicecut.domain.signals import HeatPoint, SignalPeak, SourceName, SourceSignal

FIXTURE = Path(__file__).parents[2] / "fixtures" / "heatmap_regular_100.json"


class TestCommentTimestamps:
    def test_parses_minutes_and_hours_and_ignores_impossible_times(self) -> None:
        text = "12:34 cười xỉu, 1:02:09 mới đỉnh, 99:99 không phải, tỉ số 3:0, lúc 0:00"
        assert parse_timestamps(text, 4000) == (754.0, 3729.0)
        assert parse_timestamps("1:02:09", 3000) == ()  # beyond the video

    def test_clock_times_inside_longer_numbers_are_not_timestamps(self) -> None:
        assert parse_timestamps("tỉ lệ 12:34:56:78 và 1:2345", 90_000) == ()

    def test_a_crowd_makes_a_peak_and_likes_help_but_are_capped(self) -> None:
        comments = [CommentText("47:30 đỉnh", 3)] * 6 + [CommentText("20:00", 100_000)]
        result = comment_peaks(comments, 6000)
        assert result.peaks[0].center_s == pytest.approx(2865.0)  # bin 47:30-48:00
        assert result.peaks[0].strength == 1.0 and result.stamped_comments == 7
        assert result.peaks[1].strength < 0.5  # a single comment, however liked

    def test_confidence_grows_with_evidence_up_to_full_at_eight(self) -> None:
        few = comment_peaks([CommentText("5:00")] * 2, 600)
        many = comment_peaks([CommentText("5:00")] * 12, 600)
        assert few.confidence == pytest.approx(0.25) and many.confidence == 1.0

    def test_no_timestamps_no_peaks(self) -> None:
        result = comment_peaks([CommentText("hay quá")], 600)
        assert result.peaks == () and result.confidence == 0.0


class TestHeatmap:
    def load(self) -> list[HeatPoint]:
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        return [HeatPoint(p["start_time"], p["end_time"], p["value"]) for p in data["heatmap"]]

    def test_real_curve_gives_prominent_peaks_only(self) -> None:
        points = self.load()
        peaks = heatmap_peaks(points, HeatmapConfig())
        assert peaks and all(p.strength >= 0.5 for p in peaks)
        assert [p.strength for p in peaks] == sorted((p.strength for p in peaks), reverse=True)
        assert all(0 <= p.center_s <= 259 and "heatmap_value" in p.detail for p in peaks)

    def test_flat_empty_and_tiny_curves_have_no_peaks(self) -> None:
        flat = [HeatPoint(i, i + 1, 0.8) for i in range(100)]
        assert heatmap_peaks(flat, HeatmapConfig()) == ()
        assert heatmap_peaks([], HeatmapConfig()) == ()
        assert heatmap_peaks(flat[:2], HeatmapConfig()) == ()

    def test_a_single_spike_is_found_at_its_bucket_centre(self) -> None:
        curve = [HeatPoint(i * 10, i * 10 + 10, 0.1) for i in range(30)]
        curve[12] = HeatPoint(120, 130, 1.0)
        (peak,) = heatmap_peaks(curve, HeatmapConfig(min_value=0.3, prominence=0.1))
        assert peak.center_s == 125.0

    def test_smoothing_keeps_the_length(self) -> None:
        assert len(smooth([1.0, 0.0, 1.0, 0.0])) == 4 and smooth([2.0]) == [2.0]


def curve(seconds: int, level: float = -25.0, seed: int = 1) -> list[float]:
    rng = random.Random(seed)  # noqa: S311  (test data, not security)
    return [level + rng.uniform(-3, 3) for _ in range(seconds)]


class TestLoudness:
    def test_a_sustained_shout_is_found(self) -> None:
        values = curve(1200)
        for i in range(600, 606):
            values[i] += 14
        (peak,) = loudness_peaks(values, LoudnessConfig())
        assert 598 <= peak.center_s <= 607 and peak.strength > 0.4
        assert peak.detail["duration_s"] >= 2

    def test_a_blip_shorter_than_two_seconds_is_ignored(self) -> None:
        values = curve(1200)
        values[600] += 20
        assert loudness_peaks(values, LoudnessConfig()) == ()

    def test_loudness_is_judged_against_the_local_background(self) -> None:
        loud_part = curve(600, -12.0, 2)  # a loud scene: loud, but nothing stands out in it
        quiet_part = curve(600, -40.0, 3)
        quiet_part[300] += 5  # only 5 dB over its own background: below the 6 dB bar
        assert loudness_peaks(loud_part + quiet_part, LoudnessConfig()) == ()

    def test_steady_music_loses_most_of_its_score(self) -> None:
        shout, music = curve(1200, seed=4), curve(1200, seed=4)
        for i in range(600, 606):
            shout[i] += 14
        for i in range(600, 640):
            music[i] = -11.0  # a long, loud and perfectly steady passage
        (loud,) = loudness_peaks(shout, LoudnessConfig())
        (steady,) = loudness_peaks(music, LoudnessConfig())
        assert steady.strength < loud.strength * 0.6

    def test_nearby_peaks_merge_and_short_input_is_empty(self) -> None:
        values = curve(1200)
        for i in list(range(500, 504)) + list(range(510, 514)):
            values[i] += 15
        assert len(loudness_peaks(values, LoudnessConfig())) == 1
        assert loudness_peaks([-20.0], LoudnessConfig()) == ()

    def test_baseline_has_one_value_per_second(self) -> None:
        assert len(local_baseline([1.0] * 123, 300)) == 123


def peaks(*centres: float, strength: float = 0.8) -> tuple[SignalPeak, ...]:
    return tuple(SignalPeak(c, strength) for c in centres)


class TestRegions:
    CONFIG = RegionConfig()

    def test_two_sources_pointing_together_beat_one_source_alone(self) -> None:
        signals = [
            SourceSignal(SourceName.CHAT, peaks(1000, 2000)),
            SourceSignal(SourceName.COMMENTS, peaks(1010)),
        ]
        plan = build_regions(signals, self.CONFIG, 3600)
        first = plan.regions[0]
        assert first.sources == ("chat", "comments") and first.peak_s in (1000, 1010)
        assert first.start_s >= 980 and first.end_s <= 1040 and plan.regions[1].sources == ("chat",)

    def test_a_source_with_little_evidence_counts_for_less(self) -> None:
        def comments_score(confidence: float) -> float:
            signals = [
                SourceSignal(SourceName.COMMENTS, peaks(500), confidence=confidence),
                SourceSignal(SourceName.CHAT, peaks(2000)),
            ]
            plan = build_regions(signals, self.CONFIG, 3600)
            return next(r.score for r in plan.regions if r.sources == ("comments",))

        assert comments_score(0.25) < comments_score(1.0) * 0.6

    def test_the_start_and_end_of_the_video_are_skipped(self) -> None:
        plan = build_regions(
            [SourceSignal(SourceName.CHAT, peaks(30, 1800, 3590))], self.CONFIG, 3600
        )
        assert [r.peak_s for r in plan.regions] == [1800]  # 2 % of 3600 s = 72 s at each end

    def test_loudness_only_regions_are_capped_and_the_rest_is_reported(self) -> None:
        config = RegionConfig(loudness_only_max=2, max_regions=10)
        signals = [SourceSignal(SourceName.LOUDNESS, peaks(500, 1000, 1500, 2000))]
        plan = build_regions(signals, config, 3600)
        assert len(plan.regions) == 2 and len(plan.dropped) == 2
        assert all("loudness" in d.reason for d in plan.dropped)

    def test_the_total_is_capped_and_multi_source_regions_come_first(self) -> None:
        config = RegionConfig(max_regions=2)
        signals = [
            SourceSignal(SourceName.CHAT, peaks(300, 900, 1500)),
            SourceSignal(SourceName.HEATMAP, peaks(1500)),
        ]
        plan = build_regions(signals, config, 3600)
        assert len(plan.regions) == 2 and plan.regions[0].peak_s == 1500
        assert "budget" in plan.dropped[0].reason

    def test_a_disabled_or_unavailable_source_is_ignored(self) -> None:
        config = RegionConfig(weights={SourceName.CHAT: 0.0, SourceName.HEATMAP: 0.7})
        signals = [
            SourceSignal(SourceName.CHAT, peaks(500)),
            SourceSignal(SourceName.COMMENTS, (), note="Comments disabled"),
            SourceSignal(SourceName.HEATMAP, peaks(900)),
        ]
        plan = build_regions(signals, config, 3600)
        assert [r.sources for r in plan.regions] == [("heatmap",)]
        assert build_regions([], self.CONFIG, 3600).regions == ()
        assert build_regions([SourceSignal(SourceName.CHAT, ())], self.CONFIG, 3600).regions == ()

    def test_close_peaks_merge_into_one_region_capped_at_the_maximum(self) -> None:
        signals = [SourceSignal(SourceName.CHAT, peaks(*[1000 + 40 * i for i in range(12)]))]
        plan = build_regions(signals, RegionConfig(max_regions=20), 6000)
        assert all(r.duration_s <= 180 for r in plan.regions)

    def test_invalid_configurations_are_refused(self) -> None:
        with pytest.raises(DomainError):
            RegionConfig(skip_edges_pct=60)
        with pytest.raises(DomainError):
            RegionConfig(max_region_s=10, min_region_s=15)

    @settings(max_examples=60, deadline=None)
    @given(
        duration=st.floats(min_value=120, max_value=40_000),
        raw=st.lists(
            st.tuples(
                st.sampled_from(list(SourceName)),
                st.floats(min_value=0, max_value=1),
                st.floats(min_value=0, max_value=1),
            ),
            max_size=60,
        ),
        max_regions=st.integers(min_value=0, max_value=8),
    )
    def test_regions_are_inside_the_video_apart_few_and_in_range(
        self, duration: float, raw: list[tuple[SourceName, float, float]], max_regions: int
    ) -> None:
        by_source: dict[SourceName, list[SignalPeak]] = {}
        for source, where, strength in raw:
            by_source.setdefault(source, []).append(SignalPeak(where * duration, strength))
        signals = [SourceSignal(s, tuple(p)) for s, p in by_source.items()]
        config = RegionConfig(max_regions=max_regions, skip_edges_pct=2.0)
        plan = build_regions(signals, config, duration)
        assert len(plan.regions) <= max_regions
        edge = duration * 0.02
        ordered = sorted(plan.regions, key=lambda r: r.start_s)
        for region in plan.regions:
            assert 0 <= region.start_s < region.end_s <= duration + 1e-9
            assert region.duration_s <= config.max_region_s + 1e-9
            assert region.start_s <= region.peak_s <= region.end_s
            assert edge - 1e-9 <= region.peak_s <= duration - edge + 1e-9
            assert 0.0 <= region.score <= 1.0
        for a, b in pairwise(ordered):
            assert a.end_s <= b.start_s + 1e-9  # never overlapping


def sentence(start: float, texts: str) -> list[Word]:
    words, t = [], start
    for text in texts.split():
        words.append(Word(text, t, t + 0.3))
        t += 0.35
    return words


def talk() -> list[Word]:
    """Three sentences with pauses: 0-1.75, 3-4.4, 6-7.4 (seconds)."""
    return (
        sentence(0.0, "ôi trời ơi thật")
        + sentence(3.0, "không thể tin được")
        + sentence(6.0, "đỉnh quá trời")
    )


class TestClipTrim:
    LIMITS = TrimLimits(min_s=2.0, max_s=8.0, pre_roll_s=3.0, post_roll_s=2.0)

    def test_sentences_are_runs_of_words_without_a_long_pause(self) -> None:
        spans = sentence_spans(talk())
        assert [round(a, 2) for a, _ in spans] == [0.0, 3.0, 6.0]
        assert [round(b, 2) for _, b in spans] == [1.35, 4.35, 7.0]
        assert sentence_spans([]) == []

    def test_a_valid_proposal_is_snapped_to_whole_sentences(self) -> None:
        # starts in the pause after sentence 1 (next sentence), ends inside sentence 3 (its end)
        trim = resolve_trim((2.2, 6.5), 10.0, 4.0, talk(), self.LIMITS)
        assert trim.origin == "ai"
        assert trim.start_s == pytest.approx(3.0) and trim.end_s == pytest.approx(7.0)

    def test_a_cut_inside_a_sentence_moves_to_its_start(self) -> None:
        trim = resolve_trim((3.8, 6.6), 10.0, 4.0, talk(), self.LIMITS)
        assert trim.start_s == pytest.approx(3.0)

    @pytest.mark.parametrize(
        "proposal",
        [None, (-1.0, 5.0), (2.0, 20.0), (5.0, 4.0), (0.0, 12.0)],
    )
    def test_unusable_proposals_fall_back_to_the_default_window(
        self, proposal: tuple[float, float] | None
    ) -> None:
        trim = resolve_trim(proposal, 10.0, 4.0, talk(), self.LIMITS)
        assert trim.origin == "default"
        assert 0 <= trim.start_s < trim.end_s <= 10.0
        assert self.LIMITS.min_s - 1e-9 <= trim.duration_s <= self.LIMITS.max_s + 1e-9

    def test_a_cut_that_is_too_short_grows_around_its_middle(self) -> None:
        trim = resolve_trim((4.0, 4.5), 10.0, 4.0, [], self.LIMITS)
        assert trim.origin == "ai" and trim.duration_s == pytest.approx(2.0)
        assert trim.start_s == pytest.approx(3.25)
        edge = resolve_trim((9.5, 10.0), 10.0, 9.8, [], self.LIMITS)
        assert edge.end_s == pytest.approx(10.0) and edge.duration_s == pytest.approx(2.0)

    def test_a_cut_that_is_too_long_stops_at_the_maximum(self) -> None:
        trim = resolve_trim((0.0, 9.5), 10.0, 4.0, [], self.LIMITS)
        assert trim.origin == "ai" and trim.duration_s == pytest.approx(8.0)

    def test_default_window_surrounds_the_peak(self) -> None:
        trim = default_trim(10.0, 4.0, [], self.LIMITS)
        assert trim.start_s <= 4.0 <= trim.end_s

    def test_a_peak_near_the_region_edge_still_gives_a_long_enough_clip(self) -> None:
        for peak in (0.2, 9.9):
            trim = default_trim(10.0, peak, [], self.LIMITS)
            assert trim.duration_s >= self.LIMITS.min_s - 1e-9 or trim.duration_s >= 2.0

    def test_limits_must_make_sense(self) -> None:
        with pytest.raises(DomainError):
            TrimLimits(min_s=30, max_s=10)

    def test_slicing_a_transcript_moves_its_times(self) -> None:
        lines = (tuple(sentence(0.0, "a b")), tuple(sentence(3.0, "c d")))
        transcript = Transcript(tuple(talk()), "vi", lines)
        part = slice_transcript(transcript, 3.0, 5.0)
        assert [w.text for w in part.words] == ["không", "thể", "tin", "được"]
        assert part.words[0].start == 0.0 and part.words[-1].end <= 2.0 + 1e-9
        assert len(part.lines) == 1


class TestRegionMerge:
    @staticmethod
    def region(start: float, end: float, peak: float, score: float, source: str) -> Region:
        return Region(start, end, peak, score, {source: score})

    def test_regions_with_a_short_gap_become_one_download(self) -> None:
        a, b = self.region(100, 150, 120, 0.9, "chat"), self.region(160, 200, 180, 0.5, "loudness")
        merged = merge_close([a, b], merge_gap_s=15, max_region_s=120)
        assert len(merged) == 1
        only = merged[0]
        assert (only.start_s, only.end_s, only.peak_s, only.score) == (100, 200, 120, 0.9)
        assert set(only.source_scores) == {"chat", "loudness"}

    def test_a_long_gap_or_a_too_long_union_keeps_them_apart(self) -> None:
        far = [self.region(0, 50, 20, 0.9, "chat"), self.region(100, 150, 120, 0.5, "chat")]
        assert len(merge_close(far, merge_gap_s=15, max_region_s=300)) == 2
        near_but_long = [
            self.region(0, 80, 20, 0.9, "chat"),
            self.region(90, 170, 120, 0.5, "chat"),
        ]
        assert len(merge_close(near_but_long, merge_gap_s=15, max_region_s=120)) == 2

    def test_zero_gap_turns_merging_off_and_chains_merge_fully(self) -> None:
        pair = [self.region(0, 40, 20, 0.9, "chat"), self.region(45, 90, 60, 0.5, "chat")]
        assert len(merge_close(pair, merge_gap_s=0, max_region_s=120)) == 2
        chain = [*pair, self.region(95, 119, 100, 0.4, "chat")]
        assert len(merge_close(chain, merge_gap_s=15, max_region_s=200)) == 1
