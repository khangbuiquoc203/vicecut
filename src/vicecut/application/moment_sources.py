"""The signals that point at moments in a past video (Strategy).

Every ``MomentSource`` answers for one kind of signal and knows nothing about the others; the
composite that combines them lives in ``moment_plan``.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Protocol

from vicecut.application.detect import MomentDetector
from vicecut.application.ports import ReplayChatSource
from vicecut.application.ports.moments import CommentFetcher, LoudnessMeter
from vicecut.application.progress import (
    AUDIO,
    CHAT_REPLAY,
    COMMENTS,
    DETECTING,
    ProgressSink,
    current_progress,
    metric_values,
    video_time,
)
from vicecut.domain.comment_signals import StampedComment, comment_peaks, stamped_comments
from vicecut.domain.heatmap import heatmap_peaks
from vicecut.domain.loudness import loudness_peaks
from vicecut.domain.models import ChatMessage, MomentCandidate, Transcript
from vicecut.domain.progress import MESSAGES, SECONDS_DONE, SECONDS_TOTAL
from vicecut.domain.regions import Region, RegionPlan
from vicecut.domain.settings_sections import MomentsSettings
from vicecut.domain.signals import SignalPeak, SourceName, SourceSignal, clamp01
from vicecut.domain.video import VideoMetadata

log = logging.getLogger(__name__)
_REPORT_EVERY = 200  # chat messages between progress updates
_FULL_CHAT = 200  # messages that make the chat signal fully trusted


@dataclass(frozen=True, slots=True)
class ScanContext:
    """One scan. ``chat_messages`` and ``comments`` are filled by their sources (they are per
    scan, not per source, because the scanner object is shared by concurrent jobs)."""

    video: VideoMetadata
    settings: MomentsSettings
    chat_messages: list[ChatMessage] = field(default_factory=list)
    comments: list[StampedComment] = field(default_factory=list)  # those naming a time
    heard: list[Transcript] = field(default_factory=list)  # the whole video's speech, if read


class MomentSource(Protocol):
    name: SourceName

    def collect(self, context: ScanContext) -> SourceSignal:
        """Peaks for this video; no peaks plus a ``note`` when there is nothing to say."""
        ...


class HeatmapSource:
    """YouTube's "Most replayed": only metadata, so it costs nothing."""

    name = SourceName.HEATMAP

    def collect(self, context: ScanContext) -> SourceSignal:
        video = context.video
        if not video.heatmap:
            return SourceSignal(
                self.name, note="YouTube has no 'Most replayed' data for this video"
            )
        peaks = heatmap_peaks(video.heatmap, context.settings.heatmap_config())
        return SourceSignal(
            self.name, peaks, note="" if peaks else "No clear peak in 'Most replayed'"
        )


class CommentTimestampSource:
    """Moments viewers point at in comments ("12:34 cười xỉu")."""

    name = SourceName.COMMENTS

    def __init__(self, fetcher: CommentFetcher) -> None:
        self._fetcher = fetcher

    def collect(self, context: ScanContext) -> SourceSignal:
        progress = current_progress()
        progress.enter(COMMENTS, "Reading the comments")
        batch = self._fetcher.fetch(context.video.stream, context.settings.comments_limit)
        if batch.disabled:
            return SourceSignal(self.name, note="Comments disabled")
        found = comment_peaks(batch.comments, context.video.duration_s)
        context.comments.extend(stamped_comments(batch.comments, context.video.duration_s))
        if not found.peaks:
            return SourceSignal(self.name, note=f"No timestamps in {len(batch.comments)} comments")
        progress.note(
            f"{found.stamped_comments} of {len(batch.comments)} comments have a timestamp"
        )
        return SourceSignal(self.name, found.peaks, found.confidence)


class LoudnessSource:
    """Loud passages (shouting, laughing, a big moment) from the audio track only."""

    name = SourceName.LOUDNESS

    def __init__(self, meter: LoudnessMeter) -> None:
        self._meter = meter

    def collect(self, context: ScanContext) -> SourceSignal:
        progress = current_progress()
        progress.enter(AUDIO, "Downloading the audio track")
        curve = self._meter.measure(context.video)
        progress.note(f"Audio track: {curve.downloaded_bytes / 1e6:.1f} MB downloaded")
        peaks = loudness_peaks(curve.db_per_second, context.settings.loudness_config())
        return SourceSignal(self.name, peaks, note="" if peaks else "No loud passage stood out")


class ChatReplaySource:
    """Chat bursts of a finished live stream. Keeps the messages so regions can show their chat."""

    name = SourceName.CHAT

    def __init__(self, replay: ReplayChatSource, detector: MomentDetector) -> None:
        self._replay = replay
        self._detector = detector

    def collect(self, context: ScanContext) -> SourceSignal:
        video = context.video
        progress = current_progress()
        if not video.was_live:
            progress.skip(CHAT_REPLAY)
            progress.skip(DETECTING)
            return SourceSignal(self.name, note="Not a live replay: no chat")
        progress.enter(CHAT_REPLAY, "Downloading the chat replay")
        messages = context.chat_messages
        reader = _Recorder(video, progress, messages)
        candidates = list(
            self._detector.detect(video.stream, reader.watch(self._replay.messages(video.stream)))
        )
        progress.complete(DETECTING)
        progress.note(f"Read {len(messages):,} chat messages, {len(candidates)} burst(s)")
        peaks = tuple(_chat_peak(c, len(messages)) for c in candidates)
        if not peaks:
            return SourceSignal(self.name, note="No chat burst stood out")
        return SourceSignal(self.name, peaks, clamp01(len(messages) / _FULL_CHAT))


def _chat_peak(candidate: MomentCandidate, total: int) -> SignalPeak:
    centre = candidate.window.start + candidate.spike_offset_s
    detail = {"chat_score": round(candidate.chat_score, 3), "chat_messages": float(total)}
    return SignalPeak(max(centre, 0.0), clamp01(candidate.chat_score), detail)


class _Recorder:
    """Passes the replay through to the detector, keeping the messages and reporting progress."""

    def __init__(
        self, video: VideoMetadata, progress: ProgressSink, sink: list[ChatMessage]
    ) -> None:
        self._video = video
        self._progress = progress
        self._sink = sink
        self._reading = False

    def watch(self, messages: Iterable[ChatMessage]) -> Iterator[ChatMessage]:
        for message in messages:
            self._start_reading()
            self._sink.append(message)
            if len(self._sink) % _REPORT_EVERY == 0:
                self._report(message.t)
            yield message
        self._start_reading()

    def _start_reading(self) -> None:
        if self._reading:
            return
        self._reading = True
        self._progress.complete(CHAT_REPLAY)
        self._progress.enter(DETECTING, "Reading the chat for bursts of reactions")

    def _report(self, offset_s: float) -> None:
        total = self._video.duration_s
        metrics = metric_values(
            **{
                MESSAGES: float(len(self._sink)),
                SECONDS_DONE: offset_s,
                SECONDS_TOTAL: total or None,
            }
        )
        text = f"Reading chat: {len(self._sink):,} messages, up to {video_time(offset_s)}"
        self._progress.update(min(offset_s / total, 1.0) if total > 0 else None, text, metrics)


@dataclass(frozen=True, slots=True)
class ScanPlan:
    """What to download and why: the regions (best first), what was left out, the raw signals."""

    video: VideoMetadata
    regions: tuple[Region, ...]
    plan: RegionPlan
    signals: tuple[SourceSignal, ...]
    chat_messages: tuple[ChatMessage, ...] = ()
    comments: tuple[StampedComment, ...] = ()
    speech: Transcript | None = None  # the whole video's speech, when the speech source read it

    def chat_between(self, start_s: float, end_s: float) -> tuple[ChatMessage, ...]:
        return tuple(m for m in self.chat_messages if start_s <= m.t <= end_s)
