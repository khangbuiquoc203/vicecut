"""How work reports what it is doing.

Handlers and the adapters below them talk to a ``ProgressSink``; they know nothing about jobs,
databases or the web. The job runner installs a sink for the duration of a job with
``use_progress`` and code anywhere in that call chain reads it with ``current_progress()``.
Outside a job (the live engine, the CLI) the sink is a no-op, so reporting is always safe.

The sink is ambient (a ``ContextVar``) on purpose: threading a progress argument through every
port (footage, transcriber, judge, renderer) would change all of them for a cross-cutting concern.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Protocol

from vicecut.domain.progress import ItemStatus, Metrics

# Stage keys (the Studio UI has a label for each).
METADATA, CHAT_REPLAY, DETECTING = "metadata", "chat_replay", "detecting"
DOWNLOADING, TRANSCRIBING, RATING, RENDERING = "downloading", "transcribing", "rating", "rendering"
HOOK = "hook"
COMMENTS, AUDIO, SELECTING, TRIMMING = "comments", "audio", "selecting", "trimming"
SEARCHING, CHECKING = "searching", "checking"
SPEECH = "speech"  # the whole video's speech read for moments (videos without a chat replay)
REGION_STAGES = (DOWNLOADING, TRANSCRIBING, TRIMMING, RATING)  # take turns region by region
PER_CLIP_STAGES = (DOWNLOADING, TRANSCRIBING, RATING, RENDERING)  # they take turns clip by clip


class ProgressSink(Protocol):
    def enter(self, stage: str, detail: str = "") -> None:
        """The stage starts (or resumes); it becomes the job's current stage."""
        ...

    def update(
        self,
        fraction: float | None = None,
        detail: str | None = None,
        metrics: Metrics | None = None,
    ) -> None:
        """Progress of the current stage. With item counts set, ``fraction`` is that of the
        current item."""
        ...

    def set_total(self, stages: tuple[str, ...], total: int) -> None:
        """The stages work through ``total`` items (clips)."""
        ...

    def item_done(self, stage: str) -> None:
        """One more item has passed the stage."""
        ...

    def complete(self, stage: str) -> None: ...

    def skip(self, stage: str) -> None: ...

    def item(
        self,
        key: str,
        status: ItemStatus,
        label: str | None = None,
        reason: str | None = None,
    ) -> None:
        """Adds or updates a row of the job's item list (label only needed the first time)."""
        ...

    def note(self, message: str) -> None:
        """A line for the job's log."""
        ...


class NullProgress:
    """Does nothing."""

    def enter(self, stage: str, detail: str = "") -> None:
        pass

    def update(
        self,
        fraction: float | None = None,
        detail: str | None = None,
        metrics: Metrics | None = None,
    ) -> None:
        pass

    def set_total(self, stages: tuple[str, ...], total: int) -> None:
        pass

    def item_done(self, stage: str) -> None:
        pass

    def complete(self, stage: str) -> None:
        pass

    def skip(self, stage: str) -> None:
        pass

    def item(
        self,
        key: str,
        status: ItemStatus,
        label: str | None = None,
        reason: str | None = None,
    ) -> None:
        pass

    def note(self, message: str) -> None:
        pass


_NOTHING = NullProgress()
_CURRENT: ContextVar[ProgressSink] = ContextVar("vicecut_progress", default=_NOTHING)


def current_progress() -> ProgressSink:
    return _CURRENT.get()


@contextmanager
def use_progress(sink: ProgressSink) -> Iterator[None]:
    token = _CURRENT.set(sink)
    try:
        yield
    finally:
        _CURRENT.reset(token)


def video_time(seconds: float) -> str:
    """``1:02:09`` / ``02:09``: a position in a video."""
    total = int(max(seconds, 0))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


def metric_values(**values: float | None) -> Mapping[str, float]:
    """Only the metrics that are known (``None`` is dropped)."""
    return {name: value for name, value in values.items() if value is not None}
