"""The speech source: a video without a chat replay is transcribed whole, an AI reads it chunk by
chunk, and the lines it picks become peaks (ADR 0012)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from tests.fakes import make_stream
from tests.unit.test_vod_regions import Notes
from vicecut.application.moment_sources import ScanContext
from vicecut.application.progress import use_progress
from vicecut.application.speech_source import CHUNK_S, SpeechSource
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import LiveStream, Transcript, Word
from vicecut.domain.settings_sections import MomentsSettings
from vicecut.domain.signals import SourceName
from vicecut.domain.speech_moments import SpeechPick
from vicecut.domain.video import VideoMetadata

STREAM = LiveStream("v", make_stream().channel, "GTA VI #5", False, duration_s=3 * CHUNK_S)
UPLOAD = VideoMetadata(STREAM, was_live=False)


def said(*lines: tuple[float, str]) -> Transcript:
    words: list[Word] = []
    for start, text in lines:
        words += [
            Word(w, start + i * 0.3, start + i * 0.3 + 0.25) for i, w in enumerate(text.split())
        ]
    return Transcript(tuple(words), "vi")


def talk(start: float) -> list[tuple[float, str]]:
    """Five calm lines from ``start``, two seconds apart (a chunk worth reading)."""
    return [(start + 1 + 2 * i, "bình thường thôi") for i in range(5)]


@dataclass
class Skimmer:
    transcript: Transcript
    fails: bool = False
    asked: list[str] = field(default_factory=list)

    def skim(self, video: VideoMetadata) -> Transcript:
        self.asked.append(video.stream.video_id)
        if self.fails:
            raise ExternalServiceError("CUDA out of memory")
        return self.transcript


@dataclass
class Judge:
    """Picks every line containing "ối" with 9; ``broken`` chunks fail."""

    broken: set[int] = field(default_factory=set)
    chunks: list[list[str]] = field(default_factory=list)

    def pick(self, lines: Sequence[str], title: str) -> list[SpeechPick]:
        self.chunks.append(list(lines))
        if len(self.chunks) - 1 in self.broken:
            raise ExternalServiceError("LLM JSON failed validation")
        return [SpeechPick(i, 9, "hoảng") for i, line in enumerate(lines) if "ối" in line.lower()]


def collect(source: SpeechSource, video: VideoMetadata = UPLOAD) -> tuple[object, Notes]:
    notes = Notes()
    with use_progress(notes):
        signal = source.collect(ScanContext(video, MomentsSettings()))
    return signal, notes


def test_the_lines_the_ai_picks_become_peaks() -> None:
    speech = said(
        *talk(0), (10, "chào anh em"), *talk(CHUNK_S), (CHUNK_S + 20, "ối ối chết rồi"),
        *talk(2 * CHUNK_S), (2 * CHUNK_S + 5, "đi tiếp"),
    )  # fmt: skip
    judge = Judge()
    signal, notes = collect(SpeechSource(Skimmer(speech), judge, lambda: 3))
    assert signal.source is SourceName.SPEECH  # type: ignore[attr-defined]
    assert [p.center_s for p in signal.peaks] == [CHUNK_S + 20]  # type: ignore[attr-defined]
    assert len(judge.chunks) == 3
    assert any(line.startswith("#5 [4:20] ối") for chunk in judge.chunks for line in chunk)
    assert any("lines heard" in line for line in notes.lines)


def test_a_live_replay_keeps_its_chat_and_is_not_transcribed() -> None:
    skimmer = Skimmer(said((10, "ối")))
    signal, _ = collect(SpeechSource(skimmer, Judge()), VideoMetadata(STREAM, was_live=True))
    assert signal.peaks == () and "chat" in signal.note  # type: ignore[attr-defined]
    assert skimmer.asked == []


def test_a_chunk_the_ai_fails_on_is_left_out_and_the_others_count() -> None:
    speech = said(*talk(0), (100, "ối dồi ôi"), *talk(CHUNK_S), (CHUNK_S + 100, "ối chết"))
    signal, notes = collect(SpeechSource(Skimmer(speech), Judge(broken={0})))
    assert [p.center_s for p in signal.peaks] == [CHUNK_S + 100]  # type: ignore[attr-defined]
    assert any("1 of 2 speech chunk(s)" in line for line in notes.lines)


def test_a_chunk_with_hardly_any_speech_is_not_sent() -> None:
    judge = Judge()
    collect(SpeechSource(Skimmer(said(*talk(0), (CHUNK_S + 9, "ối"))), judge))
    assert len(judge.chunks) == 1  # the second chunk has one line: music or a menu


def test_no_speech_or_no_pick_says_why() -> None:
    silent, _ = collect(SpeechSource(Skimmer(Transcript((), "vi")), Judge()))
    assert silent.peaks == () and "No speech" in silent.note  # type: ignore[attr-defined]
    calm, _ = collect(SpeechSource(Skimmer(said(*talk(0))), Judge()))
    assert calm.peaks == () and "no moment" in calm.note  # type: ignore[attr-defined]


def test_a_failed_transcription_is_the_sources_failure() -> None:
    try:
        collect(SpeechSource(Skimmer(Transcript((), "vi"), fails=True), Judge()))
    except ExternalServiceError as exc:
        assert "CUDA" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected the failure to reach PlanSession's guard")


def test_the_speech_heard_is_kept_for_the_regions_and_the_reading_is_counted() -> None:
    speech = said(*talk(0), *talk(CHUNK_S))
    context = ScanContext(UPLOAD, MomentsSettings())
    progress = Steps()
    with use_progress(progress):
        SpeechSource(Skimmer(speech), Judge(), lambda: 2).collect(context)
    assert context.heard == [speech]
    assert sorted(progress.fractions) == [0.0, 0.5, 1.0]
    assert any("part 2 of 2" in detail for detail in progress.details)


@dataclass
class Steps(Notes):
    fractions: list[float] = field(default_factory=list)
    details: list[str] = field(default_factory=list)

    def update(
        self, fraction: float | None = None, detail: str | None = None, metrics: object = None
    ) -> None:
        if fraction is not None:
            self.fractions.append(fraction)
        self.details.append(detail or "")
