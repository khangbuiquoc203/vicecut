"""Channels the user follows (or that discovery suggested), with per-channel overrides.

Status changes are table-driven: ``CHANNEL_TRANSITIONS[(status, command)]`` is the next status;
a pair missing from the table raises ``ChannelTransitionError``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from types import MappingProxyType

from vicecut.domain.app_settings import SensitivityPreset
from vicecut.domain.errors import DomainError, InvalidTransitionError
from vicecut.domain.models import Channel, LayoutKind

MIN_PRIORITY = 1
MAX_PRIORITY = 5
DEFAULT_PRIORITY = 3


class ChannelStatus(StrEnum):
    FOLLOWING = "following"
    PAUSED = "paused"
    SUGGESTED = "suggested"
    IGNORED = "ignored"
    BLOCKED = "blocked"


class ChannelCommand(StrEnum):
    FOLLOW = "follow"
    PAUSE = "pause"
    IGNORE = "ignore"
    BLOCK = "block"
    SUGGEST = "suggest"


class ChannelTransitionError(InvalidTransitionError):
    """The command is not allowed in the channel's current status."""


_S = ChannelStatus
_C = ChannelCommand
CHANNEL_TRANSITIONS: Mapping[tuple[ChannelStatus, ChannelCommand], ChannelStatus] = (
    MappingProxyType(
        {
            # Following is an explicit user choice, so it also lifts a block.
            **{(s, _C.FOLLOW): _S.FOLLOWING for s in (_S.SUGGESTED, _S.PAUSED, _S.IGNORED)},
            (_S.BLOCKED, _C.FOLLOW): _S.FOLLOWING,
            (_S.FOLLOWING, _C.PAUSE): _S.PAUSED,
            (_S.SUGGESTED, _C.IGNORE): _S.IGNORED,
            **{(s, _C.BLOCK): _S.BLOCKED for s in _S if s is not _S.BLOCKED},
            # Discovery may surface an ignored channel again; a blocked one never.
            (_S.IGNORED, _C.SUGGEST): _S.SUGGESTED,
        }
    )
)


@dataclass(frozen=True, slots=True)
class ChannelOverrides:
    """Per-channel settings. Every ``None`` means "use the global default"."""

    auto_publish: bool | None = None
    hashtags: tuple[str, ...] | None = None
    credit_name: str | None = None
    forced_layout: LayoutKind | None = None
    sensitivity: SensitivityPreset | None = None

    def __post_init__(self) -> None:
        for tag in self.hashtags or ():
            if not tag.startswith("#") or len(tag) < 2 or any(c.isspace() for c in tag):
                raise DomainError(f"invalid hashtag: {tag!r}")
        if self.credit_name is not None and not self.credit_name.strip():
            raise DomainError("credit name must not be blank (use None for the default)")


@dataclass(frozen=True, slots=True)
class ChannelStats:
    """Cached numbers for the channel list; ``None`` = no clip yet to compute it from."""

    clips_7d: int = 0
    avg_score: float | None = None
    approval_rate: float | None = None

    def __post_init__(self) -> None:
        if self.clips_7d < 0:
            raise DomainError("clips_7d must be >= 0")
        if self.avg_score is not None and not 0 <= self.avg_score <= 10:
            raise DomainError(f"avg_score out of range: {self.avg_score}")
        if self.approval_rate is not None and not 0 <= self.approval_rate <= 1:
            raise DomainError(f"approval_rate out of range: {self.approval_rate}")


@dataclass(frozen=True, slots=True)
class FollowedChannel:
    id: str
    channel: Channel
    status: ChannelStatus
    added_at: datetime
    priority: int = DEFAULT_PRIORITY
    overrides: ChannelOverrides = field(default_factory=ChannelOverrides)
    stats_cache: ChannelStats = field(default_factory=ChannelStats)
    note: str = ""  # why the channel was suggested; empty for channels the user added

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise DomainError("followed channel needs an id")
        if not MIN_PRIORITY <= self.priority <= MAX_PRIORITY:
            raise DomainError(f"priority must be in [1, 5]: {self.priority}")
        if self.added_at.tzinfo is None:
            raise DomainError("added_at must be timezone-aware")

    @property
    def is_followed(self) -> bool:
        """True when the engine should watch this channel for lives."""
        return self.status is ChannelStatus.FOLLOWING

    def follow(self) -> FollowedChannel:
        return self._apply(ChannelCommand.FOLLOW)

    def pause(self) -> FollowedChannel:
        return self._apply(ChannelCommand.PAUSE)

    def ignore(self) -> FollowedChannel:
        return self._apply(ChannelCommand.IGNORE)

    def block(self) -> FollowedChannel:
        return self._apply(ChannelCommand.BLOCK)

    def suggest(self) -> FollowedChannel:
        return self._apply(ChannelCommand.SUGGEST)

    def with_priority(self, priority: int) -> FollowedChannel:
        return replace(self, priority=priority)

    def with_overrides(self, overrides: ChannelOverrides) -> FollowedChannel:
        return replace(self, overrides=overrides)

    def with_stats(self, stats: ChannelStats) -> FollowedChannel:
        return replace(self, stats_cache=stats)

    def _apply(self, command: ChannelCommand) -> FollowedChannel:
        try:
            status = CHANNEL_TRANSITIONS[(self.status, command)]
        except KeyError:
            raise ChannelTransitionError(f"cannot {command} a {self.status} channel") from None
        return replace(self, status=status)


@dataclass(frozen=True, slots=True)
class ChannelRef:
    """What the user typed, reduced to what ``LiveFinder`` needs (UC id, or the @handle)."""

    channel_id: str
    handle: str


_HANDLE = re.compile(r"@?([\w.\-]{3,30})")
_CHANNEL_ID = re.compile(r"UC[\w\-]{22}")
_URL = re.compile(
    r"(?:https?://)?(?:www\.|m\.)?youtube\.com/(?:(?P<handle>@[\w.\-]+)|channel/(?P<id>UC[\w\-]{22}))"
    r"(?:[/?#].*)?"
)


def parse_channel_ref(text: str) -> ChannelRef:
    """Accepts ``@handle``, a bare handle, a UC… id or a youtube.com channel URL."""
    value = text.strip()
    url = _URL.fullmatch(value)
    if url:
        value = url.group("handle") or url.group("id")
    if _CHANNEL_ID.fullmatch(value):
        return ChannelRef(value, value)
    handle = _HANDLE.fullmatch(value)
    if handle is None:
        raise DomainError(f"not a YouTube channel (use @handle or a channel link): {text!r}")
    return ChannelRef(f"@{handle.group(1)}", f"@{handle.group(1)}")
