"""Ports added for ViceCut Studio (web UI): events, jobs, engine runtime, clip review, channels."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from vicecut.application.events import IntegrationEvent
from vicecut.domain.accounts import Account, AccountMethod, AccountStatus
from vicecut.domain.channels import FollowedChannel
from vicecut.domain.clips import ClipCopy, ClipStatus
from vicecut.domain.jobs import Job
from vicecut.domain.models import Channel, Verdict
from vicecut.domain.progress import JobLogLine


class EventPublisher(Protocol):
    def publish(self, event: IntegrationEvent) -> None: ...


@dataclass(frozen=True, slots=True)
class SequencedEvent:
    seq: int
    event: IntegrationEvent


class EventStream(Protocol):
    """Subscribers get every event published after they subscribed (SSE)."""

    def subscribe(self, handler: Callable[[SequencedEvent], None]) -> Callable[[], None]:
        """Returns the unsubscribe function."""
        ...


JobParams = Mapping[str, str]


@dataclass(frozen=True, slots=True)
class JobRecord:
    """A domain ``Job`` with what the runner needs around it (params, timestamps)."""

    job: Job
    params: JobParams
    created_at: datetime
    updated_at: datetime


class JobRepository(Protocol):
    def save(self, record: JobRecord) -> None: ...

    def get(self, job_id: str) -> JobRecord:
        """Raises ``NotFoundError``."""
        ...

    def list_recent(self, limit: int) -> Sequence[JobRecord]: ...

    def unfinished(self) -> Sequence[JobRecord]: ...


class JobLogRepository(Protocol):
    """A short log per job: the newest ``JOB_LOG_LIMIT`` lines are kept."""

    def append(self, job_id: str, line: JobLogLine) -> None: ...

    def lines(self, job_id: str) -> Sequence[JobLogLine]:
        """Oldest first."""
        ...


class EngineRuntime(Protocol):
    """The running engine threads (supervisor, producer, publisher), owned by bootstrap."""

    def start(self, on_crash: Callable[[str], None]) -> None: ...

    def stop(self, timeout_s: float) -> None: ...


@dataclass(frozen=True, slots=True)
class ReviewableClip:
    moment_id: str
    status: ClipStatus
    path: str
    verdict: Verdict
    video_id: str
    channel_name: str


class ClipReviewStore(Protocol):
    def reviewable(self, moment_id: str) -> ReviewableClip:
        """Raises ``NotFoundError``."""
        ...

    def set_status(self, moment_id: str, status: ClipStatus) -> None: ...

    def save_copy(self, moment_id: str, copy: ClipCopy) -> None: ...


class WatchlistSource(Protocol):
    """Which channels the engine watches; read on every tick so UI changes apply at once."""

    def followed(self) -> Sequence[Channel]:
        """Highest priority first."""
        ...

    def blocked_ids(self) -> frozenset[str]: ...


class ChannelRepository(WatchlistSource, Protocol):
    def save(self, channel: FollowedChannel) -> None:
        """Insert or update by ``id``; ``channel.channel.channel_id`` is unique."""
        ...

    def get(self, channel_id: str) -> FollowedChannel:
        """By FollowedChannel id. Raises ``NotFoundError``."""
        ...

    def has_youtube_channel(self, youtube_id: str) -> bool: ...

    def count(self) -> int: ...

    def delete(self, channel_id: str) -> None:
        """Raises ``NotFoundError``."""
        ...


class AccountRepository(Protocol):
    def list(self) -> Sequence[Account]:
        """Oldest first."""
        ...

    def get(self, account_id: str) -> Account:
        """Raises ``NotFoundError``."""
        ...

    def has_name(self, name: str) -> bool: ...

    def save(self, account: Account) -> None: ...

    def delete(self, account_id: str) -> None:
        """Raises ``NotFoundError``."""
        ...

    def names(self) -> tuple[str, ...]:
        """For the publisher: every account it may post to (read on each publish)."""
        ...


class ClipThumbnails(Protocol):
    def of(self, video: str) -> str:
        """The path of a small still of the clip video at ``video`` (made on first use).
        Raises ``ExternalServiceError``."""
        ...


class AccountReadiness(Protocol):
    """Whether an account can post right now (a saved browser profile / token); no network."""

    def status(self, name: str, method: AccountMethod) -> AccountStatus: ...
