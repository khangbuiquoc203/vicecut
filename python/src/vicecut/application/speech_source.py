"""The streamer's speech as a moment source, for videos without a chat replay (ADR 0012).

An upload has no chat to tell where viewers reacted, so the whole video's speech is transcribed in
one fast pass and an AI reads it a few minutes at a time, picking the lines worth a clip. A live
replay keeps its chat: transcribing hours of audio would only repeat what the chat says, slower.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence

from vicecut.application.moment_sources import ScanContext
from vicecut.application.parallel import in_parallel
from vicecut.application.ports.moments import SpeechMomentJudge, SpeechSkimmer
from vicecut.application.progress import SPEECH, ProgressSink, current_progress, video_time
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.signals import SignalPeak, SourceName, SourceSignal
from vicecut.domain.speech_moments import (
    SpeechPick,
    numbered_lines,
    speech_chunks,
    speech_peaks,
)
from vicecut.domain.transcript_lines import SpokenLine, spoken_lines

CHUNK_S = 240.0  # four minutes of speech: about 2-3 thousand tokens, inside a 4k context
MIN_LINES = 5  # a chunk with fewer lines (music, a menu, silence) is not worth an AI call


class SpeechSource:
    name = SourceName.SPEECH

    def __init__(
        self,
        skimmer: SpeechSkimmer,
        judge: SpeechMomentJudge,
        workers: Callable[[], int] = lambda: 1,
    ) -> None:
        self._skimmer = skimmer
        self._judge = judge
        self._workers = workers  # chunks read at once (``ai.llm_parallel``)

    def collect(self, context: ScanContext) -> SourceSignal:
        video = context.video
        if video.was_live:
            return SourceSignal(self.name, note="A live replay: its chat shows the reactions")
        progress = current_progress()
        progress.enter(SPEECH, "Transcribing the whole video")
        heard = self._skimmer.skim(video)
        context.heard.append(heard)  # the regions are cut from it, not transcribed again
        lines = spoken_lines(heard)
        if not lines:
            return SourceSignal(self.name, note="No speech heard")
        progress.note(f"Speech: {len(lines):,} lines heard in {video_time(video.duration_s)}")
        peaks = self._peaks(speech_chunks(lines, CHUNK_S), video.stream.title, progress)
        if not peaks:
            return SourceSignal(self.name, note="The AI found no moment in the speech")
        return SourceSignal(self.name, tuple(peaks))

    def _peaks(
        self, chunks: Sequence[Sequence[SpokenLine]], title: str, progress: ProgressSink
    ) -> list[SignalPeak]:
        """Several chunks at once; a chunk the AI fails on is left out, the others still count.
        Chunks with hardly any speech are not sent."""
        worth = [chunk for chunk in chunks if len(chunk) >= MIN_LINES]
        read = _Reading(self._judge, title, len(worth), progress)
        progress.update(0.0, f"The AI reads the speech ({len(worth)} part(s))")

        answers = in_parallel(worth, read, self._workers())
        failed = sum(1 for picks in answers if picks is None)
        if failed:
            progress.note(f"The AI could not read {failed} of {len(worth)} speech chunk(s)")
        return [
            peak
            for chunk, picks in zip(worth, answers, strict=True)
            if picks is not None
            for peak in speech_peaks(chunk, picks)
        ]


class _Reading:
    """One chunk read by the AI (in a worker thread), counting the chunks done for the job."""

    def __init__(
        self, judge: SpeechMomentJudge, title: str, total: int, progress: ProgressSink
    ) -> None:
        self._judge, self._title, self._total, self._progress = judge, title, total, progress
        self._done = 0
        self._lock = threading.Lock()

    def __call__(self, chunk: Sequence[SpokenLine]) -> list[SpeechPick] | None:
        try:
            return self._judge.pick(numbered_lines(chunk), self._title)
        except ExternalServiceError:
            return None
        finally:
            with self._lock:
                self._done += 1
                done = self._done
            self._progress.update(
                done / self._total, f"The AI reads the speech: part {done} of {self._total}"
            )
