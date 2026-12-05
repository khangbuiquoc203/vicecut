"""Clip aggregate: a detected moment, its rendered versions and its review/publishing status.

The state machine is table-driven:
``CLIP_TRANSITIONS[(status, command)]`` is the next status; a missing pair raises
``ClipTransitionError``. Every command returns a new ``Clip``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType

from vicecut.domain.errors import DomainError, InvalidTransitionError
from vicecut.domain.models import LayoutKind, Verdict


class ClipStatus(StrEnum):
    DETECTED = "detected"
    REJECTED_AUTO = "rejected_auto"
    RENDERED = "rendered"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    SCHEDULED = "scheduled"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    FAILED = "failed"


class ClipCommand(StrEnum):
    RECORD_VERDICT = "record_verdict"
    REJECT_AUTO = "reject_auto"
    ADD_VERSION = "add_version"
    SEND_TO_REVIEW = "send_to_review"
    AUTO_APPROVE = "auto_approve"
    APPROVE = "approve"
    REJECT = "reject"
    REOPEN = "reopen"  # undo a rejection: back to review
    REQUEST_RERENDER = "request_rerender"
    SCHEDULE = "schedule"
    CANCEL_SCHEDULE = "cancel_schedule"
    START_PUBLISHING = "start_publishing"
    MARK_PUBLISHED = "mark_published"
    MARK_FAILED = "mark_failed"
    RETRY = "retry"
    EDIT_COPY = "edit_copy"


class ClipTransitionError(InvalidTransitionError):
    """The command is not allowed in the clip's current status."""


# TikTok's caption limit; the hashtag cap keeps posts from looking like spam.
MAX_CAPTION_LENGTH = 2200
MAX_HASHTAGS = 30

_S = ClipStatus
_C = ClipCommand
CLIP_TRANSITIONS: Mapping[tuple[ClipStatus, ClipCommand], ClipStatus] = MappingProxyType(
    {
        (_S.DETECTED, _C.RECORD_VERDICT): _S.DETECTED,
        (_S.DETECTED, _C.REJECT_AUTO): _S.REJECTED_AUTO,
        (_S.DETECTED, _C.ADD_VERSION): _S.RENDERED,
        (_S.RENDERED, _C.ADD_VERSION): _S.RENDERED,  # the re-render job delivers a new version
        (_S.RENDERED, _C.SEND_TO_REVIEW): _S.PENDING_REVIEW,
        (_S.RENDERED, _C.AUTO_APPROVE): _S.APPROVED,
        (_S.PENDING_REVIEW, _C.APPROVE): _S.APPROVED,
        (_S.PENDING_REVIEW, _C.REJECT): _S.REJECTED,
        (_S.REJECTED, _C.REOPEN): _S.PENDING_REVIEW,
        (_S.PENDING_REVIEW, _C.REQUEST_RERENDER): _S.RENDERED,
        (_S.APPROVED, _C.SCHEDULE): _S.SCHEDULED,
        (_S.SCHEDULED, _C.CANCEL_SCHEDULE): _S.APPROVED,
        (_S.SCHEDULED, _C.START_PUBLISHING): _S.PUBLISHING,
        (_S.PUBLISHING, _C.MARK_PUBLISHED): _S.PUBLISHED,
        (_S.PUBLISHING, _C.MARK_FAILED): _S.FAILED,
        (_S.FAILED, _C.RETRY): _S.SCHEDULED,
        **{(s, _C.EDIT_COPY): s for s in _S if s is not _S.PUBLISHED},
    }
)

_UNRENDERED = frozenset({ClipStatus.DETECTED, ClipStatus.REJECTED_AUTO})


@dataclass(frozen=True, slots=True)
class Trim:
    """Seconds cut from the start (head) and the end (tail) of the moment window."""

    head_s: float = 0.0
    tail_s: float = 0.0

    def __post_init__(self) -> None:
        if self.head_s < 0 or self.tail_s < 0:
            raise DomainError(f"trim must be >= 0: {self.head_s}, {self.tail_s}")


@dataclass(frozen=True, slots=True)
class ClipVersion:
    """One render of a clip. Versions are numbered 1, 2, 3... and never deleted."""

    n: int
    path: Path
    layout: LayoutKind
    hook: str
    trim: Trim
    duration: float
    created_at: datetime

    def __post_init__(self) -> None:
        if self.n < 1:
            raise DomainError(f"version number must be >= 1: {self.n}")
        if self.duration <= 0:
            raise DomainError(f"version duration must be > 0: {self.duration}")
        if self.created_at.tzinfo is None:
            raise DomainError("created_at must be timezone-aware")


@dataclass(frozen=True, slots=True)
class ClipCopy:
    """The text published with the clip, editable by the user until it is published."""

    caption: str = ""
    hashtags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if len(self.caption) > MAX_CAPTION_LENGTH:
            raise DomainError(f"caption is longer than {MAX_CAPTION_LENGTH} characters")
        if len(self.hashtags) > MAX_HASHTAGS:
            raise DomainError(f"at most {MAX_HASHTAGS} hashtags")
        for tag in self.hashtags:
            if not tag.startswith("#") or len(tag) < 2 or any(c.isspace() for c in tag):
                raise DomainError(f"invalid hashtag: {tag!r}")


@dataclass(frozen=True, slots=True)
class Clip:
    """``status_reason``: why it was (auto-)rejected or why publishing failed."""

    id: str
    moment_id: str
    status: ClipStatus = ClipStatus.DETECTED
    versions: tuple[ClipVersion, ...] = ()
    verdict: Verdict | None = None
    copy: ClipCopy = field(default_factory=ClipCopy)
    status_reason: str = ""

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.moment_id.strip():
            raise DomainError("clip needs an id and a moment id")
        if [v.n for v in self.versions] != list(range(1, len(self.versions) + 1)):
            raise DomainError("clip versions must be numbered 1..n in order")
        if self.status not in _UNRENDERED and not self.versions:
            raise DomainError(f"a {self.status} clip needs at least one rendered version")
        if self.status is ClipStatus.FAILED and not self.status_reason.strip():
            raise DomainError("a failed clip needs the publishing error")

    @property
    def next_version_n(self) -> int:
        return len(self.versions) + 1

    @property
    def current_version(self) -> ClipVersion:
        if not self.versions:
            raise DomainError(f"clip {self.id} has not been rendered yet")
        return self.versions[-1]

    def allowed_commands(self) -> frozenset[ClipCommand]:
        return frozenset(cmd for (status, cmd) in CLIP_TRANSITIONS if status is self.status)

    def record_verdict(self, verdict: Verdict) -> Clip:
        """The judge's decision; its caption and hashtags seed the editable copy."""
        self._next(ClipCommand.RECORD_VERDICT)
        return replace(self, verdict=verdict, copy=ClipCopy(verdict.caption, verdict.hashtags))

    def reject_auto(self, reason: str) -> Clip:
        return self._move(ClipCommand.REJECT_AUTO, reason)

    def add_version(self, version: ClipVersion) -> Clip:
        """Append a render; ``version.n`` must be ``next_version_n`` (older versions stay)."""
        status = self._next(ClipCommand.ADD_VERSION)
        if version.n != self.next_version_n:
            raise DomainError(f"expected version {self.next_version_n}, got {version.n}")
        return replace(self, status=status, versions=(*self.versions, version))

    def send_to_review(self) -> Clip:
        return self._move(ClipCommand.SEND_TO_REVIEW)

    def auto_approve(self) -> Clip:
        return self._move(ClipCommand.AUTO_APPROVE)

    def approve(self) -> Clip:
        return self._move(ClipCommand.APPROVE)

    def reject(self, reason: str) -> Clip:
        return self._move(ClipCommand.REJECT, reason)

    def reopen(self) -> Clip:
        """Undo a rejection: back to review (the rejection reason is dropped)."""
        return self._move(ClipCommand.REOPEN)

    def request_rerender(self) -> Clip:
        return self._move(ClipCommand.REQUEST_RERENDER)

    def schedule(self) -> Clip:
        return self._move(ClipCommand.SCHEDULE)

    def cancel_schedule(self) -> Clip:
        return self._move(ClipCommand.CANCEL_SCHEDULE)

    def start_publishing(self) -> Clip:
        return self._move(ClipCommand.START_PUBLISHING)

    def mark_published(self) -> Clip:
        return self._move(ClipCommand.MARK_PUBLISHED)

    def mark_failed(self, error: str) -> Clip:
        return self._move(ClipCommand.MARK_FAILED, error)

    def retry(self) -> Clip:
        return self._move(ClipCommand.RETRY)

    def edit_copy(self, copy: ClipCopy) -> Clip:
        """Change caption/hashtags; allowed in every status except ``published``."""
        self._next(ClipCommand.EDIT_COPY)
        return replace(self, copy=copy)

    def _move(self, command: ClipCommand, reason: str = "") -> Clip:
        return replace(self, status=self._next(command), status_reason=reason)

    def _next(self, command: ClipCommand) -> ClipStatus:
        try:
            return CLIP_TRANSITIONS[(self.status, command)]
        except KeyError:
            raise ClipTransitionError(f"cannot {command} a {self.status} clip") from None
