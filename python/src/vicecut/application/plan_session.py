"""One scan's run of the moment sources, from start to plan (used by ``CompositeMomentSource``).

The sources that only wait on the network (comments, the audio track, the chat replay) run in the
background. The chat replay of a long stream is by far the slowest (minutes: its pages are fetched
one after another), so the regions the other sources point at are available early
(``early_regions``) and the scanner analyses them while the chat is still loading; ``finish`` then
waits for the chat and builds the plan from every signal.
"""

from __future__ import annotations

import logging
import threading
from concurrent.futures import Future, ThreadPoolExecutor

from vicecut.application.moment_sources import MomentSource, ScanContext, ScanPlan
from vicecut.application.progress import (
    AUDIO,
    CHAT_REPLAY,
    COMMENTS,
    DETECTING,
    SELECTING,
    SPEECH,
    NullProgress,
    ProgressSink,
    current_progress,
    use_progress,
    video_time,
)
from vicecut.application.step_times import StepTimes, current_step_times, timed, use_step_times
from vicecut.domain.comment_signals import StampedComment
from vicecut.domain.errors import ExternalServiceError, LoginRequiredError
from vicecut.domain.models import Transcript
from vicecut.domain.progress import Metrics
from vicecut.domain.region_model import Region, RegionConfig
from vicecut.domain.regions import build_regions
from vicecut.domain.signals import SourceName, SourceSignal

log = logging.getLogger(__name__)
_BACKGROUND = frozenset(
    {SourceName.COMMENTS, SourceName.LOUDNESS, SourceName.CHAT, SourceName.SPEECH}
)
_STAGE_OF = {
    SourceName.COMMENTS: COMMENTS,
    SourceName.LOUDNESS: AUDIO,
    SourceName.CHAT: CHAT_REPLAY,
    SourceName.SPEECH: SPEECH,
}
_LABEL = {
    SourceName.COMMENTS: "Reading the comments",
    SourceName.LOUDNESS: "Measuring loudness",
    SourceName.CHAT: "Reading the chat replay",
    SourceName.SPEECH: "Reading the speech",
}


class _Buffered(NullProgress):
    """The progress of a background source. Its log lines are kept until the scan waits for it;
    from then on (``go_live``) its lines and its progress reach the job at once, so a long source
    (the speech of a 4-hour video) does not look stuck."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._lines: list[str] = []
        self._live: ProgressSink | None = None

    def go_live(self, sink: ProgressSink) -> None:
        with self._lock:
            for line in self._lines:
                sink.note(line)
            self._lines, self._live = [], sink

    def note(self, message: str) -> None:
        with self._lock:
            if self._live is None:
                self._lines.append(message)
                return
            self._live.note(message)

    def update(
        self,
        fraction: float | None = None,
        detail: str | None = None,
        metrics: Metrics | None = None,
    ) -> None:
        with self._lock:
            live = self._live
        if live is not None:
            live.update(fraction, detail, metrics)


class PlanSession:
    def __init__(
        self, sources: list[MomentSource], context: ScanContext, config: RegionConfig
    ) -> None:
        self._sources = sources
        self._context = context
        self._config = config
        self._found: dict[SourceName, SourceSignal] = {}
        weights = context.settings.weights()
        background = [s for s in sources if _in_background(s.name, context) and weights[s.name] > 0]
        self._pool = ThreadPoolExecutor(max_workers=max(len(background), 1))
        times = current_step_times()
        self._buffers = {s.name: _Buffered() for s in background}
        self._pending: dict[SourceName, Future[SourceSignal]] = {
            s.name: self._pool.submit(_quietly, s, context, times, self._buffers[s.name])
            for s in background
        }
        progress = current_progress()
        for source in sources:
            if source.name not in self._pending:
                self._found[source.name] = self._collect(source, progress)

    def chat_pending(self) -> bool:
        """The chat replay is still loading (only then is an early pass worth it)."""
        future = self._pending.get(SourceName.CHAT)
        return future is not None and not future.done()

    def early_regions(self) -> tuple[Region, ...]:
        """The regions every source but the chat points at (waits for those sources only)."""
        progress = current_progress()
        for name in list(self._pending):
            if name is not SourceName.CHAT:
                self._found[name] = self._collected(name, progress)
        signals = [s for name, s in self._found.items() if name is not SourceName.CHAT]
        return build_regions(signals, self._config, self._context.video.duration_s).regions

    def comments(self) -> tuple[StampedComment, ...]:
        """The comments that name a time (complete once ``early_regions`` or ``finish`` ran)."""
        return tuple(self._context.comments)

    def speech(self) -> Transcript | None:
        """The whole video's speech, when the speech source transcribed it (complete once
        ``early_regions`` or ``finish`` ran): the regions are cut from it instead of transcribed
        again."""
        return self._context.heard[0] if self._context.heard else None

    def finish(self) -> ScanPlan:
        """Waits for every source still running and builds the plan from all of them."""
        progress = current_progress()
        try:
            for name in list(self._pending):
                self._found[name] = self._collected(name, progress)
        finally:
            self._pool.shutdown(wait=False, cancel_futures=True)
        signals = tuple(self._found[s.name] for s in self._sources)
        return self._plan(signals, progress)

    def abort(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)

    def _plan(self, signals: tuple[SourceSignal, ...], progress: ProgressSink) -> ScanPlan:
        progress.enter(SELECTING, "Choosing the regions worth downloading")
        video = self._context.video
        regions = build_regions(signals, self._config, video.duration_s)
        for dropped in regions.dropped:
            progress.note(
                f"Left out {video_time(dropped.region.peak_s)} "
                f"({', '.join(dropped.region.sources)}): {dropped.reason}"
            )
        progress.note(f"{len(regions.regions)} region(s) chosen from {len(signals)} source(s)")
        progress.complete(SELECTING)
        chat = tuple(self._context.chat_messages)
        return ScanPlan(
            video, regions.regions, regions, signals, chat, self.comments(), self.speech()
        )

    def _collect(self, source: MomentSource, progress: ProgressSink) -> SourceSignal:
        stage = _STAGE_OF.get(source.name)
        if self._context.settings.weights()[source.name] <= 0:
            _skip(stage, progress)
            progress.note(f"{source.name} is switched off")
            return SourceSignal(source.name, note="switched off")
        signal = _safely(source, self._context)
        _finish(stage, signal, progress)
        return signal

    def _collected(self, name: SourceName, progress: ProgressSink) -> SourceSignal:
        stage = _STAGE_OF[name]
        progress.enter(stage, _LABEL[name])
        self._buffers[name].go_live(progress)
        signal = self._pending.pop(name).result()
        _finish(stage, signal, progress)
        if name is SourceName.CHAT:
            progress.complete(DETECTING)
        return signal


def _in_background(name: SourceName, context: ScanContext) -> bool:
    """A video that was never live has no chat replay: its chat source answers at once, so it runs
    here (a background one could still look "loading" and start a needless early pass)."""
    if name is SourceName.CHAT and not context.video.was_live:
        return False
    return name in _BACKGROUND


def _skip(stage: str | None, progress: ProgressSink) -> None:
    if stage is not None:
        progress.skip(stage)
        if stage == CHAT_REPLAY:
            progress.skip(DETECTING)


def _finish(stage: str | None, signal: SourceSignal, progress: ProgressSink) -> None:
    if signal.peaks:
        progress.note(f"{signal.source}: {len(signal.peaks)} peak(s)")
    else:
        progress.note(f"{signal.source}: skipped. {signal.note}")
    if stage is not None:
        progress.complete(stage)


def _quietly(
    source: MomentSource, context: ScanContext, times: StepTimes | None, buffered: _Buffered
) -> SourceSignal:
    """In a worker thread, reporting through ``buffered``."""
    with use_progress(buffered), use_step_times(times):
        return _safely(source, context)


def _safely(source: MomentSource, context: ScanContext) -> SourceSignal:
    try:
        with timed(f"{source.name} source"):
            return source.collect(context)
    except LoginRequiredError as exc:
        return SourceSignal(source.name, note=f"needs a YouTube sign-in: {exc}")
    except ExternalServiceError as exc:
        log.warning("moment source %s failed: %s", source.name, exc)
        return SourceSignal(source.name, note=str(exc)[:200])
