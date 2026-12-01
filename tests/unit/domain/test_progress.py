"""Multi-stage progress: weights, skipped stages, monotonic progress, ETA, JSON round trip."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vicecut.domain.errors import DomainError
from vicecut.domain.eta import SpeedEstimate
from vicecut.domain.progress import (
    ItemProgress,
    ItemStatus,
    JobProgress,
    StagePlan,
    StageProgress,
    StageStatus,
)
from vicecut.domain.progress_codec import progress_from_dict, progress_to_dict

T0 = datetime(2026, 11, 22, 12, 0, tzinfo=UTC)
PLAN = (StagePlan("a", 1), StagePlan("b", 3), StagePlan("c", 6))


def fresh() -> JobProgress:
    return JobProgress.planned(PLAN, T0)


def test_overall_is_the_weighted_mean() -> None:
    progress = fresh().entering("a", "x", T0)
    progress = progress.with_stage(progress.stage("a").finished(), T0)
    progress = progress.entering("b", "", T0)
    progress = progress.with_stage(progress.stage("b").advanced(0.5), T0)
    assert progress.overall == pytest.approx((1 * 1.0 + 3 * 0.5) / 10)


def test_skipping_a_stage_shares_its_weight_out_again() -> None:
    progress = fresh()
    progress = progress.with_stage(progress.stage("c").skipped(), T0)
    progress = progress.with_stage(progress.stage("a").finished(), T0)
    assert progress.overall == pytest.approx(1 / 4)  # a (1) of a + b (1 + 3)
    assert progress.stage("c").status is StageStatus.SKIPPED


def test_only_a_pending_stage_can_be_skipped() -> None:
    progress = fresh().entering("a", "", T0)
    with pytest.raises(DomainError):
        progress.stage("a").skipped()


def test_a_stage_never_goes_backwards() -> None:
    stage = StageProgress("x", 1).started().advanced(0.6).advanced(0.2)
    assert stage.fraction == 0.6
    assert stage.advanced(5).fraction == 1.0  # clamped


def test_items_set_the_fraction_and_total_never_drops_below_done() -> None:
    stage = StageProgress("x", 1).started().with_items(2, 5)
    assert stage.fraction == pytest.approx(0.4)
    assert stage.with_items(6, 5).items_total == 6


def test_completed_settles_every_stage() -> None:
    progress = fresh().entering("a", "", T0).entering("b", "", T0)
    done = progress.completed(T0)
    statuses = {s.key: s.status for s in done.stages}
    assert statuses == {"a": StageStatus.DONE, "b": StageStatus.DONE, "c": StageStatus.SKIPPED}
    assert done.overall == 1.0 and done.current_stage is None and done.eta_s == 0.0


def test_failing_marks_the_current_stage_or_the_first_pending_one() -> None:
    running = fresh().entering("b", "", T0).failing("interrupted", T0)
    assert running.stage("b").status is StageStatus.FAILED
    assert running.stage("b").error == "interrupted"
    never_started = fresh().failing("boom", T0)
    assert never_started.stage("a").status is StageStatus.FAILED


def test_duplicate_keys_and_unknown_current_stage_are_rejected() -> None:
    with pytest.raises(DomainError):
        JobProgress.planned((StagePlan("a"), StagePlan("a")), T0)
    with pytest.raises(DomainError):
        JobProgress((StageProgress("a", 1),), T0, T0, current_stage="zzz")


def test_json_round_trip_keeps_everything() -> None:
    progress = fresh().entering("b", "Downloading", T0)
    stage = progress.stage("b").advanced(0.4, None, {"bytes_done": 3.0, "speed_x": 2.5})
    progress = progress.with_stage(stage.with_items(1, 4), T0)
    progress = progress.with_items(
        (ItemProgress("m1", "12:00", ItemStatus.REJECTED, None, "score 3"),), T0
    ).with_eta(42.0)
    assert progress_from_dict(progress_to_dict(progress)) == progress


def test_the_codec_refuses_damaged_data_with_a_domain_error() -> None:
    good = progress_to_dict(fresh())
    for field, value in (("stages", "no"), ("stages", [1]), ("started_at", 5), ("eta_s", "soon")):
        with pytest.raises(DomainError):
            progress_from_dict({**good, field: value})
    stage = {**good["stages"][0], "weight": True}  # type: ignore[index]
    with pytest.raises(DomainError):
        progress_from_dict({**good, "stages": [stage]})


_ops = st.lists(
    st.tuples(
        st.sampled_from(["a", "b", "c"]),
        st.sampled_from(["advance", "finish", "skip", "enter"]),
        st.floats(min_value=-0.5, max_value=1.5, allow_nan=False),
    ),
    max_size=40,
)


@given(_ops)
def test_overall_stays_in_range_and_never_decreases(ops: list[tuple[str, str, float]]) -> None:
    progress, last = fresh(), 0.0
    for key, op, value in ops:
        stage = progress.stage(key)
        try:
            if op == "advance" and stage.status is StageStatus.RUNNING:
                progress = progress.with_stage(stage.advanced(value), T0)
            elif op == "finish" and stage.status is not StageStatus.SKIPPED:
                progress = progress.with_stage(stage.finished(), T0)
            elif op == "skip":
                progress = progress.with_stage(stage.skipped(), T0)
            elif op == "enter":
                progress = progress.entering(key, "", T0)
        except DomainError:
            continue  # an invalid transition is refused; the state is unchanged
        assert 0.0 <= progress.overall <= 1.0
        assert progress.overall >= last - 1e-9
        last = progress.overall


class TestSpeedEstimate:
    def test_no_number_with_too_few_samples_or_too_little_time(self) -> None:
        estimate = SpeedEstimate()
        for t, fraction in ((0, 0.0), (1, 0.1)):  # two samples
            estimate = estimate.observe(t, fraction)
        assert estimate.seconds_left(0.1) is None
        quick = SpeedEstimate()
        for t, fraction in ((0, 0.0), (1, 0.1), (2, 0.2), (3, 0.3)):  # four samples, 3 s
            quick = quick.observe(t, fraction)
        assert quick.seconds_left(0.3) is None

    def test_steady_progress_gives_the_right_remaining_time(self) -> None:
        estimate = SpeedEstimate()
        for second in range(0, 11):
            estimate = estimate.observe(second, second * 0.05)  # 5 % a second
        assert estimate.reliable
        assert estimate.seconds_left(0.5) == pytest.approx(10.0)
        assert estimate.seconds_total() == pytest.approx(20.0)

    def test_the_average_follows_a_change_of_speed(self) -> None:
        estimate = SpeedEstimate()
        fraction = 0.0
        for second in range(0, 8):
            fraction += 0.01
            estimate = estimate.observe(second, fraction)
        slow = estimate.seconds_left(fraction)
        for second in range(8, 16):
            fraction += 0.1
            estimate = estimate.observe(second, fraction)
        assert slow is not None
        fast = estimate.seconds_left(min(fraction, 0.99))
        assert fast is not None and fast < slow

    def test_barely_started_progress_gives_no_absurd_forecast(self) -> None:
        estimate = SpeedEstimate()
        for second in range(0, 30):  # 0.0003 % in half a minute: a download of unknown size
            estimate = estimate.observe(second, second * 1e-6)
        assert estimate.speed is not None and estimate.speed > 0
        assert estimate.seconds_left(3e-5) is None and estimate.seconds_total() is None

    def test_a_forecast_beyond_a_day_is_dropped(self) -> None:
        estimate = SpeedEstimate()
        for second in range(0, 30):  # 1.5 % in 30 s is 33 minutes in all: fine
            estimate = estimate.observe(second, second * 0.0005)
        assert estimate.seconds_left(0.015) is not None
        slow = SpeedEstimate()
        for second in range(0, 400):  # 1 % in 400 s: 11 hours; with a smaller step, more than a day
            slow = slow.observe(second * 10, second * 1e-6 * 3)
        assert slow.seconds_left(0.0012) is None

    def test_a_stalled_stage_has_no_estimate(self) -> None:
        estimate = SpeedEstimate()
        for second in range(0, 12):
            estimate = estimate.observe(second, 0.3)
        assert estimate.seconds_left(0.3) is None


def test_progress_time_fields_are_kept_as_given() -> None:
    later = T0 + timedelta(seconds=3)
    progress = fresh().entering("a", "", later)
    assert progress.started_at == T0 and progress.updated_at == later
