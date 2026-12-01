"""Where a clip's status goes once its post is published or fails.

The publication queue posts the clip; the clip follows its post through the clip state machine
(``CLIP_TRANSITIONS``). A clip already at the post's outcome, or in a status no post comes from
(rejected, detected), has nothing to do: the path is empty.
"""

from __future__ import annotations

from collections.abc import Sequence

from vicecut.domain.clips import CLIP_TRANSITIONS, ClipCommand, ClipStatus, ClipTransitionError

_S = ClipStatus
_C = ClipCommand
# From each status a post can come from, the commands that reach PUBLISHING.
_TO_PUBLISHING: dict[ClipStatus, tuple[ClipCommand, ...]] = {
    _S.RENDERED: (_C.AUTO_APPROVE, _C.SCHEDULE, _C.START_PUBLISHING),
    _S.PENDING_REVIEW: (_C.APPROVE, _C.SCHEDULE, _C.START_PUBLISHING),
    _S.APPROVED: (_C.SCHEDULE, _C.START_PUBLISHING),
    _S.SCHEDULED: (_C.START_PUBLISHING,),
    _S.FAILED: (_C.RETRY, _C.START_PUBLISHING),
    _S.PUBLISHING: (),
}


def path_to_published(status: ClipStatus) -> tuple[ClipCommand, ...]:
    """The commands that take a clip from ``status`` to PUBLISHED (empty: nothing to do)."""
    if status not in _TO_PUBLISHING:
        return ()
    return (*_TO_PUBLISHING[status], _C.MARK_PUBLISHED)


def path_to_failed(status: ClipStatus) -> tuple[ClipCommand, ...]:
    """The commands that take a clip from ``status`` to FAILED (empty: nothing to do)."""
    if status is _S.FAILED or status not in _TO_PUBLISHING:
        return ()
    return (*_TO_PUBLISHING[status], _C.MARK_FAILED)


def follow(status: ClipStatus, commands: Sequence[ClipCommand]) -> ClipStatus:
    """Applies ``commands`` in order; raises ``ClipTransitionError`` on a step the table lacks."""
    for command in commands:
        if (status, command) not in CLIP_TRANSITIONS:
            raise ClipTransitionError(f"cannot {command} a {status} clip")
        status = CLIP_TRANSITIONS[(status, command)]
    return status
