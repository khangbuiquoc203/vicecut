"""In-memory implementations of the application ports, for tests."""

from __future__ import annotations

import itertools
import threading
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from vicecut.application.ports import (
    ClipSummary,
    HookContext,
    HookRequest,
    JudgeInput,
    RenderRequest,
    RenderResult,
)
from vicecut.domain.errors import ExternalServiceError, NotFoundError
from vicecut.domain.hooks import HookCandidate, HookDecision, HookKind
from vicecut.domain.models import (
    Channel,
    ChatMessage,
    LayoutKind,
    LiveStream,
    MomentCandidate,
    MomentStatus,
    Publication,
    PublicationStatus,
    RenderedClip,
    TimeWindow,
    Transcript,
    Verdict,
    Word,
)


def make_stream(
    video_id: str = "vid1", auto: bool = False, viewers: int = 2_000, live: bool = False
) -> LiveStream:
    channel = Channel(f"UC_{video_id}", f"@{video_id}", f"Streamer {video_id}", auto)
    return LiveStream(video_id, channel, f"Live {video_id}", live, viewers)


class FakeClock:
    def __init__(self, start: datetime | None = None) -> None:
        self.current = start or datetime(2026, 11, 21, 12, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.current

    def advance(self, **kwargs: float) -> None:
        self.current += timedelta(**kwargs)


class SequentialIds:
    def __init__(self, prefix: str = "id") -> None:
        self._counter = itertools.count(1)
        self._prefix = prefix

    def new_id(self) -> str:
        return f"{self._prefix}{next(self._counter)}"


@dataclass
class FakeFootage:
    calls: list[TimeWindow] = field(default_factory=list)

    def fetch(self, stream: LiveStream, window: TimeWindow, workdir: Path) -> Path:
        self.calls.append(window)
        path = workdir / "source.mp4"
        path.write_bytes(b"fake")
        return path


@dataclass
class FakeTranscriber:
    hints: list[str] = field(default_factory=list)

    def transcribe(self, media: Path, hint: str = "") -> Transcript:
        self.hints.append(hint)
        return Transcript((Word("trời", 0.0, 0.4), Word("ơi", 0.4, 0.8)), "vi")


@dataclass
class FakeEditor:
    """Replaces the transcript with ``result`` (if given) and records the context."""

    result: Transcript | None = None
    contexts: list[str] = field(default_factory=list)

    def edit(self, transcript: Transcript, context: str) -> Transcript:
        self.contexts.append(context)
        return self.result or transcript


@dataclass
class FakeHookWriter:
    """Returns ``text`` as a CREATIVE hook (or fails) and records requests."""

    text: str = "Ủa xe tôi đâu"
    fail: bool = False
    requests: list[HookRequest] = field(default_factory=list)

    def write(self, request: HookRequest) -> HookDecision:
        self.requests.append(request)
        if self.fail:
            raise ExternalServiceError("llm down")
        chosen = HookCandidate(self.text, HookKind.CREATIVE, humor_score=7)
        return HookDecision(chosen, (chosen,))


@dataclass
class InMemoryHookContexts:
    contexts: dict[str, HookContext] = field(default_factory=dict)

    def save(self, context: HookContext) -> None:
        self.contexts[context.moment_id] = context

    def load(self, moment_id: str) -> HookContext:
        if moment_id not in self.contexts:
            raise NotFoundError(moment_id)
        return self.contexts[moment_id]


@dataclass
class FakeJudge:
    score: int = 8
    fail: bool = False
    hook: str = "Hook!"
    caption: str = "Caption hay"
    requests: list[JudgeInput] = field(default_factory=list)

    def judge(self, request: JudgeInput) -> Verdict:
        self.requests.append(request)
        if self.fail:
            raise ExternalServiceError("llm down")
        return Verdict(self.score, self.hook, self.caption, ("#gaming",), "funny", "ok")


@dataclass
class FakeRenderer:
    requests: list[RenderRequest] = field(default_factory=list)

    def render(self, request: RenderRequest) -> RenderResult:
        self.requests.append(request)
        request.output.parent.mkdir(parents=True, exist_ok=True)
        request.output.write_bytes(b"mp4")
        return RenderResult(request.output, 45.0, LayoutKind.BLUR_BACKGROUND)


@dataclass
class FakePublisher:
    fail: bool = False
    posts: list[tuple[str, Path, str]] = field(default_factory=list)

    def publish(self, account: str, video: Path, caption: str) -> str:
        if self.fail:
            raise ExternalServiceError("upload failed")
        self.posts.append((account, video, caption))
        return f"post-{len(self.posts)}"


@dataclass
class FakeNotifier:
    messages: list[str] = field(default_factory=list)

    def notify(self, text: str) -> None:
        self.messages.append(text)


@dataclass
class InMemoryStore:
    moments: dict[str, MomentCandidate] = field(default_factory=dict)
    statuses: dict[str, tuple[MomentStatus, str]] = field(default_factory=dict)
    clips: dict[str, tuple[RenderedClip, Verdict]] = field(default_factory=dict)
    publications: dict[str, Publication] = field(default_factory=dict)

    def has_overlapping_moment(self, video_id: str, window: TimeWindow) -> bool:
        return any(
            m.stream.video_id == video_id and m.window.overlaps(window)
            for m in self.moments.values()
        )

    def save_moment(self, candidate: MomentCandidate) -> None:
        self.moments[candidate.id] = candidate
        self.statuses[candidate.id] = (MomentStatus.DETECTED, "")

    def mark_moment(self, moment_id: str, status: MomentStatus, reason: str = "") -> None:
        self.statuses[moment_id] = (status, reason)

    def save_clip(self, clip: RenderedClip, verdict: Verdict) -> None:
        self.clips[clip.moment_id] = (clip, verdict)

    def clip_summaries(self) -> Sequence[ClipSummary]:
        published = {
            p.moment_id
            for p in self.publications.values()
            if p.status is PublicationStatus.PUBLISHED
        }
        return [
            ClipSummary(
                moment_id,
                verdict.hook,
                clip.path,
                moment_id in published,
                window=self.moments[moment_id].window if moment_id in self.moments else None,
            )
            for moment_id, (clip, verdict) in self.clips.items()
        ]

    def update_clip_hook(self, moment_id: str, hook: str) -> None:
        clip, verdict = self.clips[moment_id]
        self.clips[moment_id] = (clip, replace(verdict, hook=hook))

    def add_publication(self, publication: Publication) -> None:
        self.publications[publication.id] = publication

    def publications_with_status(self, status: PublicationStatus) -> Sequence[Publication]:
        return [p for p in self.publications.values() if p.status is status]

    def update_publication(self, publication: Publication) -> None:
        self.publications[publication.id] = publication

    def published_times(self, account: str, since: datetime) -> Sequence[datetime]:
        return [
            p.published_at
            for p in self.publications.values()
            if p.account == account and p.published_at is not None and p.published_at >= since
        ]

    def get_publication(self, publication_id: str) -> Publication | None:
        return self.publications.get(publication_id)


def chat_burst(
    start: float, seconds: float, per_second: float, text: str = "ok"
) -> list[ChatMessage]:
    """Evenly spaced messages: ``per_second`` msgs/s for ``seconds`` starting at ``start``."""
    count = int(seconds * per_second)
    return [ChatMessage(start + i / per_second, f"u{i}", text) for i in range(count)]


@dataclass
class ListChat:
    messages_list: list[ChatMessage]

    def messages(
        self, stream: LiveStream, stop: threading.Event | None = None
    ) -> Iterable[ChatMessage]:
        return iter(self.messages_list)
