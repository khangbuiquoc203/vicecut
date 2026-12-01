"""Demo-mode jobs: walk through the same stages as the real ones, with invented numbers, so the
Studio's progress views (stages, MB/s, items, log) can be seen and tested without any real work."""

from __future__ import annotations

import time

from vicecut.application.ports import JobParams
from vicecut.application.progress import (
    AUDIO,
    CHAT_REPLAY,
    COMMENTS,
    DETECTING,
    DOWNLOADING,
    HOOK,
    METADATA,
    RATING,
    REGION_STAGES,
    RENDERING,
    SELECTING,
    SPEECH,
    TRANSCRIBING,
    TRIMMING,
    ProgressSink,
    current_progress,
)
from vicecut.application.use_cases.job_handlers import REHOOK_STAGES, SCAN_VOD_STAGES
from vicecut.application.use_cases.jobs import CancelToken, ProgressReporter
from vicecut.domain.progress import (
    BYTES_DONE,
    BYTES_PER_S,
    BYTES_TOTAL,
    MESSAGES,
    SECONDS_DONE,
    SECONDS_TOTAL,
    SPEED_X,
    ItemStatus,
    StagePlan,
)

_MOMENTS = (
    (
        "12:41",
        "Rage quit after a lucky headshot",
        8,
        "Great reaction, clear story",
        "chat + comments",
    ),
    ("47:09", "The unexpected jump scare", 4, "Lacks context for a new viewer", "loudness"),
    ("1:02:17", "Squad wipes the final boss", 9, "Big payoff, loud chat", "chat + loudness"),
    ("1:30:55", "Dropped phone live", 7, "Funny, short and clear", "comments"),
)
_TICKS = 6  # progress updates per stage
_SCAN_SLOWDOWN = 3  # a scan is long: its ticks are step_s/3 apart (about 18 s in all)


class DemoScanJob:
    kind: str
    stages: tuple[StagePlan, ...] = SCAN_VOD_STAGES

    def __init__(self, kind: str, step_s: float) -> None:
        self.kind = kind
        self._pause = step_s / _SCAN_SLOWDOWN

    def run(self, params: JobParams, progress: ProgressReporter, cancel: CancelToken) -> str:
        sink = current_progress()
        self._metadata(sink)
        self._comments(sink)
        self._audio(sink)
        self._chat(sink)
        sink.enter(SELECTING, "Choosing the regions worth downloading")
        self._wait(1)
        sink.note(f"{len(_MOMENTS)} region(s) chosen from 4 source(s) (demo)")
        sink.complete(SELECTING)
        sink.set_total(REGION_STAGES, len(_MOMENTS))
        for key, (at, _hook, _score, _why, found_by) in enumerate(_MOMENTS):
            label = f"{at} · {found_by} · score 0.{82 - key * 7}"
            sink.item(f"m{key}", ItemStatus.PENDING, label=label)
        good = [self._region(sink, f"m{k}", m) for k, m in enumerate(_MOMENTS)]
        for stage in REGION_STAGES:
            sink.complete(stage)
        winners = [key for key, ok in enumerate(good) if ok]
        sink.set_total((RENDERING,), len(winners))
        for key in winners:
            self._render(sink, f"m{key}", _MOMENTS[key][1])
        sink.complete(RENDERING)
        sink.note(f"{len(winners)} clip(s) made from {len(_MOMENTS)} region(s) (demo)")
        return f"{len(winners)} clips from {len(_MOMENTS)} moments (demo)"

    def _metadata(self, sink: ProgressSink) -> None:
        sink.enter(METADATA, "Reading the video's details")
        self._wait(1)
        sink.note("Video: Demo stream, 2:03:10, no Most replayed data (demo)")
        sink.complete(METADATA)

    def _comments(self, sink: ProgressSink) -> None:
        sink.enter(COMMENTS, "Reading the comments")
        self._wait(2)
        sink.note("38 of 500 comments have a timestamp (demo)")
        sink.complete(COMMENTS)

    def _audio(self, sink: ProgressSink) -> None:
        sink.enter(AUDIO, "Downloading the audio track")
        self._ticks(sink, "Downloading the audio track", 45.0e6)
        sink.update(None, "Measuring the loudness of the audio track")
        self._wait(2)
        sink.note("Audio track: 45.0 MB downloaded (demo)")
        sink.complete(AUDIO)
        sink.enter(SPEECH, "Reading the speech")
        sink.note("speech: skipped. A live replay: its chat shows the reactions")
        sink.complete(SPEECH)

    def _chat(self, sink: ProgressSink) -> None:
        sink.enter(CHAT_REPLAY, "Downloading the chat replay")
        self._ticks(sink, "Downloading the chat replay", 3.2e6)
        sink.complete(CHAT_REPLAY)
        sink.enter(DETECTING, "Reading the chat for bursts of reactions")
        for tick in range(1, _TICKS + 1):
            done, total = tick / _TICKS * 7390.0, 7390.0
            metrics = {MESSAGES: tick * 8_400.0, SECONDS_DONE: done, SECONDS_TOTAL: total}
            sink.update(tick / _TICKS, f"Reading chat: {tick * 8_400:,} messages", metrics)
            self._wait(1)
        sink.complete(DETECTING)

    def _region(self, sink: ProgressSink, key: str, moment: tuple[str, str, int, str, str]) -> bool:
        at, _hook, score, why, _found_by = moment
        sink.item(key, ItemStatus.RUNNING)
        sink.enter(DOWNLOADING, f"Downloading the region around {at}")
        sink.note(f"Downloading region around {at}")
        self._ticks(sink, f"Downloading the region around {at}", 38.2e6)
        sink.item_done(DOWNLOADING)
        sink.enter(TRANSCRIBING, "Transcribing the speech")
        self._speed_ticks(sink, "Transcribing the speech")
        sink.item_done(TRANSCRIBING)
        sink.enter(TRIMMING, "Asking the AI where the clip starts and ends")
        self._wait(2)
        sink.note("Clip 00:35-01:20 in the region (ai)")
        sink.item_done(TRIMMING)
        sink.enter(RATING, "Asking the AI to rate the clip")
        self._wait(2)
        sink.item_done(RATING)
        if score < 6:
            sink.item(key, ItemStatus.REJECTED, reason=f"score {score}: {why}")
            sink.note(f"Region {at} rejected by AI: score {score}: {why}")
            return False
        return True

    def _render(self, sink: ProgressSink, key: str, hook: str) -> None:
        sink.enter(RENDERING, "Rendering the vertical clip")
        self._speed_ticks(sink, "Rendering the vertical clip")
        sink.item_done(RENDERING)
        sink.item(key, ItemStatus.DONE)
        sink.note(f"Clip rendered (45 s): {hook}")

    def _ticks(self, sink: ProgressSink, detail: str, total_bytes: float) -> None:
        for tick in range(1, _TICKS + 1):
            done = total_bytes * tick / _TICKS
            metrics = {BYTES_DONE: done, BYTES_TOTAL: total_bytes, BYTES_PER_S: 6.1e6}
            sink.update(tick / _TICKS, detail, metrics)
            self._wait(1)

    def _speed_ticks(self, sink: ProgressSink, detail: str) -> None:
        for tick in range(1, _TICKS + 1):
            metrics = {SECONDS_DONE: tick * 7.5, SECONDS_TOTAL: 45.0, SPEED_X: 2.4}
            sink.update(tick / _TICKS, detail, metrics)
            self._wait(1)

    def _wait(self, ticks: int) -> None:
        time.sleep(self._pause * ticks)


class DemoRehookJob:
    kind: str
    stages: tuple[StagePlan, ...] = REHOOK_STAGES

    def __init__(self, kind: str, step_s: float) -> None:
        self.kind = kind
        self._pause = step_s / _TICKS

    def run(self, params: JobParams, progress: ProgressReporter, cancel: CancelToken) -> str:
        sink = current_progress()
        sink.enter(HOOK, "Asking the AI for a new hook")
        time.sleep(self._pause * 3)
        sink.complete(HOOK)
        sink.enter(RENDERING, "Rendering the clip with the new hook")
        for tick in range(1, _TICKS + 1):
            metrics = {SECONDS_DONE: tick * 7.5, SECONDS_TOTAL: 45.0, SPEED_X: 2.4}
            sink.update(tick / _TICKS, None, metrics)
            time.sleep(self._pause)
        return "New hook (demo)"
