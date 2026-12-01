"""A clip follows its post: every status a post can come from reaches the post's outcome."""

from __future__ import annotations

import pytest

from vicecut.domain.clip_publishing import follow, path_to_failed, path_to_published
from vicecut.domain.clips import ClipCommand, ClipStatus, ClipTransitionError

_FROM_A_POST = (
    ClipStatus.RENDERED,
    ClipStatus.PENDING_REVIEW,
    ClipStatus.APPROVED,
    ClipStatus.SCHEDULED,
    ClipStatus.PUBLISHING,
    ClipStatus.FAILED,
)
_NO_POST = (ClipStatus.DETECTED, ClipStatus.REJECTED, ClipStatus.REJECTED_AUTO)


@pytest.mark.parametrize("status", _FROM_A_POST)
def test_a_published_post_makes_the_clip_published(status: ClipStatus) -> None:
    assert follow(status, path_to_published(status)) is ClipStatus.PUBLISHED


@pytest.mark.parametrize("status", [s for s in _FROM_A_POST if s is not ClipStatus.FAILED])
def test_a_failed_post_makes_the_clip_failed(status: ClipStatus) -> None:
    assert follow(status, path_to_failed(status)) is ClipStatus.FAILED


@pytest.mark.parametrize("status", _NO_POST)
def test_clips_no_post_comes_from_are_left_alone(status: ClipStatus) -> None:
    assert path_to_published(status) == ()
    assert path_to_failed(status) == ()


def test_a_clip_already_at_the_outcome_has_nothing_to_do() -> None:
    assert path_to_published(ClipStatus.PUBLISHED) == ()
    assert path_to_failed(ClipStatus.FAILED) == ()
    assert path_to_failed(ClipStatus.PUBLISHED) == ()


def test_a_step_the_state_machine_lacks_is_refused() -> None:
    with pytest.raises(ClipTransitionError):
        follow(ClipStatus.REJECTED, (ClipCommand.MARK_PUBLISHED,))
