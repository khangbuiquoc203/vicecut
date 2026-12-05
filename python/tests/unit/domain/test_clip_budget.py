"""How many clips a video gives: a set number per hour of video."""

from __future__ import annotations

import pytest

from vicecut.domain.clip_budget import MAX_CLIPS_PER_VIDEO, clips_for
from vicecut.domain.errors import DomainError


@pytest.mark.parametrize(
    "hours, clips", [(1.0, 5), (3.0, 15), (0.5, 3), (1.3, 7), (0.05, 1), (2.1, 11)]
)
def test_five_an_hour_rounded_to_the_nearest_clip(hours: float, clips: int) -> None:
    assert clips_for(hours * 3600, 5) == clips


def test_a_very_long_video_stops_at_the_cap() -> None:
    assert clips_for(20 * 3600, 5) == MAX_CLIPS_PER_VIDEO


def test_an_unknown_length_still_gives_one_clip() -> None:
    assert clips_for(0, 5) == 1


@pytest.mark.parametrize("duration, per_hour", [(-1.0, 5), (3600.0, 0)])
def test_the_inputs_make_sense(duration: float, per_hour: int) -> None:
    with pytest.raises(DomainError):
        clips_for(duration, per_hour)
