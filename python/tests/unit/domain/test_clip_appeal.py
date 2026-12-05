"""How much a clip should catch a scroller: what the AI heard, and how much happens on screen."""

from __future__ import annotations

import pytest

from vicecut.domain.clip_appeal import ACTION_WEIGHT, clip_appeal
from vicecut.domain.errors import DomainError


def test_without_a_look_at_the_picture_the_rating_alone_counts() -> None:
    assert clip_appeal(7, None) == 7


def test_a_wild_picture_lifts_a_clip_over_a_calm_one_rated_a_bit_higher() -> None:
    assert clip_appeal(6, 10) > clip_appeal(7, 2)
    assert clip_appeal(8, 8) == pytest.approx(8.0)
    assert clip_appeal(0, 10) == pytest.approx(10 * ACTION_WEIGHT)


@pytest.mark.parametrize("score, action", [(11, 5), (5, -1), (5, 11)])
def test_both_are_on_a_ten_point_scale(score: int, action: int) -> None:
    with pytest.raises(DomainError):
        clip_appeal(score, action)
