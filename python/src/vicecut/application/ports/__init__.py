"""Ports: every external capability the use cases need, as structural interfaces.

Adapters implement these; tests use in-memory fakes. Nothing here imports an adapter.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from vicecut.domain.hooks import HookDecision
from vicecut.domain.models import (
    Channel,
    ChatLine,
    ChatMessage,
    LayoutKind,
    LiveStream,
    MomentCandidate,
    MomentStatus,
    ProducedClip,
    Publication,
    PublicationStatus,
    RenderedClip,
    TimeWindow,
    Transcript,
    Verdict,
)
from vicecut.domain.screen import Webcam


class Clock(Protocol):
    def now(self) -> datetime: ...


class IdFactory(Protocol):
    def new_id(self) -> str: ...


# --- YouTube -----------------------------------------------------------------------------


class LiveFinder(Protocol):
    """Checks whether a known channel is live right now."""

    def find_live(self, channel: Channel) -> LiveStream | None: ...


class LiveDiscovery(Protocol):
    """Finds live streams we are not watching yet (Vietnamese GTA 6 livestreams)."""

    def discover(self) -> Sequence[LiveStream]: ...


class VideoResolver(Protocol):
    """Resolves a video URL (past broadcast) into stream metadata."""

    def resolve(self, url: str) -> LiveStream: ...


class LiveChatSource(Protocol):
    def messages(self, stream: LiveStream, stop: threading.Event) -> Iterable[ChatMessage]: ...


class ReplayChatSource(Protocol):
    def messages(self, stream: LiveStream) -> Iterable[ChatMessage]: ...


class Recorder(Protocol):
    """Continuously records a live stream so moments can be cut after chat reacts."""

    def start(self, stream: LiveStream) -> None: ...

    def stop(self, stream: LiveStream) -> None: ...


class FootageSource(Protocol):
    """Produces a local media file covering ``window`` on the stream timeline."""

    def fetch(self, stream: LiveStream, window: TimeWindow, workdir: Path) -> Path: ...


# --- AI / media ------------------------------------------------------------------------------


class Transcriber(Protocol):
    def transcribe(self, media: Path, hint: str = "") -> Transcript:
        """``hint``: context (channel, stream title) that helps spell names and slang."""
        ...


class SubtitleEditor(Protocol):
    def edit(self, transcript: Transcript, context: str) -> Transcript:
        """Fix recognition mistakes, mask profanity and split into lines by meaning.

        Must not raise on bad model output: return the transcript unchanged instead, so a
        flaky reviewer never costs a clip.
        """
        ...


@dataclass(frozen=True, slots=True)
class JudgeInput:
    stream: LiveStream
    transcript: Transcript
    chat_sample: tuple[str, ...]
    chat_score: float
    evidence: tuple[str, ...] = ()  # why the moment was chosen (domain.audience_evidence)


class MomentJudge(Protocol):
    """Rates a moment and writes the caption. The on-screen hook is ``HookWriter``'s job."""

    def judge(self, request: JudgeInput) -> Verdict: ...


@dataclass(frozen=True, slots=True)
class HookRequest:
    """Everything the hook writer may look at; transcript and chat are untrusted data."""

    stream: LiveStream
    transcript: Transcript
    chat_lines: tuple[ChatLine, ...]
    spike_offset_s: float
    scene: str = ""  # what the picture shows, from the picture check (may be wrong in details)


class HookWriter(Protocol):
    """Writes the on-screen hook. Raises ``ExternalServiceError`` or ``NoHookCandidateError`` when
    it cannot; ``FallbackHookWriter`` then asks a simpler writer."""

    def write(self, request: HookRequest) -> HookDecision: ...


@dataclass(frozen=True, slots=True)
class HookContext:
    """What a clip was made from, kept so its hook can be rewritten and re-rendered later."""

    moment_id: str
    request: HookRequest
    source: Path
    credit: str
    output: Path
    webcam: Webcam | None = None  # the video's webcam overlay; the clip keeps it when re-rendered


class HookContextStore(Protocol):
    def save(self, context: HookContext) -> None: ...

    def load(self, moment_id: str) -> HookContext:
        """Raises ``NotFoundError`` when the clip has no saved context."""
        ...


@dataclass(frozen=True, slots=True)
class RenderRequest:
    moment_id: str
    source: Path
    transcript: Transcript
    hook: str
    credit: str
    output: Path
    webcam: Webcam | None = None  # None: the clip has no webcam panel


@dataclass(frozen=True, slots=True)
class RenderResult:
    path: Path
    duration_s: float
    layout: LayoutKind


class ClipRenderer(Protocol):
    def render(self, request: RenderRequest) -> RenderResult: ...


# --- Publishing -------------------------------------------------------------------------------


class Publisher(Protocol):
    """Uploads a finished clip to one TikTok account; returns a reference to the post."""

    def publish(self, account: str, video: Path, caption: str) -> str: ...


class Notifier(Protocol):
    def notify(self, text: str) -> None: ...


class MomentProducer(Protocol):
    """Turns a moment into a rendered clip (``ClipProducer``, or one rebuilt from settings)."""

    def produce(self, candidate: MomentCandidate) -> ProducedClip | None: ...


class Rehooker(Protocol):
    def rehook(self, moment_id: str) -> HookDecision: ...


# --- Persistence ------------------------------------------------------------------------------


class MomentStore(Protocol):
    def has_overlapping_moment(self, video_id: str, window: TimeWindow) -> bool:
        """A moment of this video that overlaps ``window`` and was rendered or rejected."""
        ...

    def save_moment(self, candidate: MomentCandidate) -> None: ...

    def mark_moment(self, moment_id: str, status: MomentStatus, reason: str = "") -> None: ...

    def save_clip(self, clip: RenderedClip, verdict: Verdict) -> None: ...

    def clip_summaries(self) -> Sequence[ClipSummary]: ...

    def update_clip_hook(self, moment_id: str, hook: str) -> None: ...


@dataclass(frozen=True, slots=True)
class ClipSummary:
    """A rendered clip as stored; ``window`` is None when its moment record is gone."""

    moment_id: str
    hook: str
    path: Path
    published: bool
    video_id: str = ""
    channel_name: str = ""
    window: TimeWindow | None = None


class PublicationStore(Protocol):
    def add_publication(self, publication: Publication) -> None: ...

    def publications_with_status(self, status: PublicationStatus) -> Sequence[Publication]: ...

    def update_publication(self, publication: Publication) -> None: ...

    def published_times(self, account: str, since: datetime) -> Sequence[datetime]: ...

    def get_publication(self, publication_id: str) -> Publication | None: ...


from vicecut.application.ports.settings import (  # noqa: E402  (re-exported settings ports)
    Environment,
    FramePreviewer,
    LlmProbe,
    LlmProbeResult,
    SecretVault,
    SettingsHistoryEntry,
    SettingsProvider,
    SettingsRepository,
    TestMessenger,
)
from vicecut.application.ports.studio import (  # noqa: E402  (re-exported Studio ports)
    AccountReadiness,
    AccountRepository,
    ChannelRepository,
    ClipReviewStore,
    EngineRuntime,
    EventPublisher,
    EventStream,
    JobLogRepository,
    JobParams,
    JobRecord,
    JobRepository,
    ReviewableClip,
    SequencedEvent,
    WatchlistSource,
)

__all__ = [
    "AccountReadiness",
    "AccountRepository",
    "ChannelRepository",
    "ClipReviewStore",
    "EngineRuntime",
    "Environment",
    "EventPublisher",
    "EventStream",
    "FramePreviewer",
    "JobLogRepository",
    "JobParams",
    "JobRecord",
    "JobRepository",
    "LlmProbe",
    "LlmProbeResult",
    "ReviewableClip",
    "SecretVault",
    "SequencedEvent",
    "SettingsHistoryEntry",
    "SettingsProvider",
    "SettingsRepository",
    "TestMessenger",
    "WatchlistSource",
]
