"""Use case: the user approves, rejects or edits the copy of a clip in Studio.

Status changes follow the table in ``domain.clips``. Approving a rendered clip moves it
through review → approved → scheduled and puts a publication in the queue.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from vicecut.application.events import clip_status_changed
from vicecut.application.ports import ClipReviewStore, EventPublisher, ReviewableClip
from vicecut.application.publish import ApprovedClip, PublishService
from vicecut.domain.clips import (
    CLIP_TRANSITIONS,
    MAX_HASHTAGS,
    ClipCommand,
    ClipCopy,
    ClipStatus,
    ClipTransitionError,
)
from vicecut.domain.models import Channel, LiveStream
from vicecut.domain.post_text import sanitize_hashtags


@dataclass(frozen=True, slots=True)
class ClipReviewDeps:
    store: ClipReviewStore
    publisher: PublishService
    events: EventPublisher


@dataclass(frozen=True, slots=True)
class ClipCopyEdit:
    """Caption and hashtags as the user typed them (hashtags may lack the '#')."""

    caption: str
    hashtags: tuple[str, ...]


class ClipReviewService:
    def __init__(self, deps: ClipReviewDeps) -> None:
        self._deps = deps

    def approve(self, moment_id: str) -> ClipStatus:
        clip = self._deps.store.reviewable(moment_id)
        approved = _apply(clip.status, _review_path(clip.status, ClipCommand.APPROVE))
        self._deps.publisher.enqueue_approved(_approved_clip(clip))
        return self._save(moment_id, _apply(approved, (ClipCommand.SCHEDULE,)))

    def reject(self, moment_id: str) -> ClipStatus:
        clip = self._deps.store.reviewable(moment_id)
        return self._save(
            moment_id, _apply(clip.status, _review_path(clip.status, ClipCommand.REJECT))
        )

    def reopen(self, moment_id: str) -> ClipStatus:
        """Undo a rejection: the clip is back in review."""
        clip = self._deps.store.reviewable(moment_id)
        return self._save(moment_id, _apply(clip.status, (ClipCommand.REOPEN,)))

    def post_preview(self, moment_id: str) -> str:
        """The caption a post of this clip would carry now (template and base hashtags)."""
        return self._deps.publisher.caption_for(
            _approved_clip(self._deps.store.reviewable(moment_id))
        )

    def edit_copy(self, moment_id: str, edit: ClipCopyEdit) -> None:
        """Allowed until the clip is published; posts still waiting get the new caption."""
        clip = self._deps.store.reviewable(moment_id)
        _apply(clip.status, (ClipCommand.EDIT_COPY,))
        copy = ClipCopy(edit.caption.strip(), sanitize_hashtags(edit.hashtags, MAX_HASHTAGS))
        self._deps.store.save_copy(moment_id, copy)
        self._deps.publisher.recaption(_approved_clip(self._deps.store.reviewable(moment_id)))
        self._deps.events.publish(clip_status_changed(moment_id, clip.status.value))

    def _save(self, moment_id: str, status: ClipStatus) -> ClipStatus:
        self._deps.store.set_status(moment_id, status)
        self._deps.events.publish(clip_status_changed(moment_id, status.value))
        return status


def _review_path(status: ClipStatus, decision: ClipCommand) -> tuple[ClipCommand, ...]:
    """A freshly rendered clip first enters review, then gets the user's decision."""
    if status is ClipStatus.RENDERED:
        return (ClipCommand.SEND_TO_REVIEW, decision)
    return (decision,)


def _apply(status: ClipStatus, commands: Sequence[ClipCommand]) -> ClipStatus:
    for command in commands:
        if (status, command) not in CLIP_TRANSITIONS:
            raise ClipTransitionError(f"cannot {command} a {status} clip")
        status = CLIP_TRANSITIONS[(status, command)]
    return status


def _approved_clip(clip: ReviewableClip) -> ApprovedClip:
    stream = LiveStream(clip.video_id, Channel("", "", clip.channel_name), "", is_live=False)
    return ApprovedClip(clip.moment_id, Path(clip.path), clip.verdict, stream)
