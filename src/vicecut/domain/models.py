"""Core domain types (ubiquitous language of the system).

Time convention: every ``t``/``start``/``end`` on a stream is a position on that stream's own
timeline in seconds. For a past broadcast (VOD) it is the video offset; for a live stream it is
the Unix epoch. Footage sources know how to map that timeline to media.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from vicecut.domain.errors import DomainError

MAX_WINDOW_SECONDS = 180.0


class LayoutKind(StrEnum):
    FACECAM_STACK = "facecam_stack"
    CENTER_CROP = "center_crop"
    BLUR_BACKGROUND = "blur_background"


class MomentStatus(StrEnum):
    DETECTED = "detected"
    REJECTED = "rejected"
    RENDERED = "rendered"
    FAILED = "failed"


class PublicationStatus(StrEnum):
    HELD = "held"
    QUEUED = "queued"
    PUBLISHED = "published"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Channel:
    """A YouTube channel we may watch."""

    channel_id: str
    handle: str
    name: str
    auto_discovered: bool = False


@dataclass(frozen=True, slots=True)
class LiveStream:
    """A live (or past live) YouTube broadcast."""

    video_id: str
    channel: Channel
    title: str
    is_live: bool
    concurrent_viewers: int = 0
    duration_s: float = 0.0  # a past broadcast's length; 0 = unknown (live, or not reported)

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.video_id}"


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """One chat message positioned on the stream timeline (see module docstring)."""

    t: float
    author: str
    text: str
    is_paid: bool = False


@dataclass(frozen=True, slots=True)
class TimeWindow:
    """A span on the stream timeline. Invariant: 0 <= start < end and length <= 180 s."""

    start: float
    end: float

    def __post_init__(self) -> None:
        if self.start < 0 or self.end <= self.start:
            raise DomainError(f"invalid window [{self.start}, {self.end}]")
        if self.duration > MAX_WINDOW_SECONDS:
            raise DomainError(f"window too long: {self.duration:.1f}s")

    @property
    def duration(self) -> float:
        return self.end - self.start

    def overlaps(self, other: TimeWindow) -> bool:
        return self.start < other.end and other.start < self.end


@dataclass(frozen=True, slots=True)
class ChatLine:
    """A chat message positioned relative to the clip start (seconds)."""

    offset_s: float
    author: str
    text: str


@dataclass(frozen=True, slots=True)
class MomentCandidate:
    """A chat-detected moment that may become a clip.

    ``spike_offset_s``: when the chat burst happens, counted from the clip start; the punchline
    is usually a few seconds before it. ``chat_lines``: timed sample of the reaction.
    """

    id: str
    stream: LiveStream
    window: TimeWindow
    chat_score: float
    signals: dict[str, float] = field(default_factory=dict)
    chat_sample: tuple[str, ...] = ()
    spike_offset_s: float = 0.0
    chat_lines: tuple[ChatLine, ...] = ()
    viewer_comments: tuple[str, ...] = ()  # comments that name this moment (untrusted text)


@dataclass(frozen=True, slots=True)
class Word:
    """A transcribed word, times relative to the clip start."""

    text: str
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class Transcript:
    words: tuple[Word, ...]
    language: str
    # Subtitle lines chosen by meaning (AI review). Empty → the renderer splits lines itself.
    lines: tuple[tuple[Word, ...], ...] = ()
    # Texts of the same audio from other recognisers (ensemble), for the AI reviewer.
    alternatives: tuple[str, ...] = ()

    @property
    def text(self) -> str:
        return " ".join(w.text.strip() for w in self.words).strip()


@dataclass(frozen=True, slots=True)
class Verdict:
    """The judge's decision about a moment, plus the copy to publish with it."""

    viral_score: int
    hook: str
    caption: str
    hashtags: tuple[str, ...]
    category: str
    reason: str

    def __post_init__(self) -> None:
        if not 0 <= self.viral_score <= 10:
            raise DomainError(f"viral_score out of range: {self.viral_score}")

    def is_publishable(self, min_score: int) -> bool:
        return self.viral_score >= min_score


@dataclass(frozen=True, slots=True)
class RenderedClip:
    moment_id: str
    path: Path
    duration_s: float
    layout: LayoutKind


@dataclass(frozen=True, slots=True)
class ProducedClip:
    """Everything needed to publish one clip."""

    candidate: MomentCandidate
    clip: RenderedClip
    verdict: Verdict


@dataclass(frozen=True, slots=True)
class Publication:
    id: str
    moment_id: str
    account: str
    clip_path: Path
    caption: str
    status: PublicationStatus
    created_at: datetime
    published_at: datetime | None = None
    remote_ref: str | None = None
    error: str | None = None
