"""How regions are downloaded: all first (several at once), small for analysis, sharp for clips."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from itertools import pairwise
from pathlib import Path

import pytest

from tests.fakes import FakeEditor, FakeFootage, FakeHookWriter, chat_burst
from tests.unit.test_vod_regions import Notes, build, scan, video
from vicecut.adapters.llm.subtitle_editor import NullSubtitleEditor
from vicecut.application.moment_sources import ScanContext
from vicecut.application.ports import HookRequest
from vicecut.application.progress import DOWNLOADING, NullProgress, use_progress
from vicecut.application.subtitles import SubtitlePipeline
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.hooks import HookDecision
from vicecut.domain.models import (
    ChatMessage,
    LiveStream,
    MomentStatus,
    TimeWindow,
    Transcript,
    Word,
)
from vicecut.domain.profanity import ProfanityFilter
from vicecut.domain.settings_sections import MomentsSettings
from vicecut.domain.signals import SourceName, SourceSignal


@dataclass
class FakeQuality:
    """Records what was asked for: (height, name, window)."""

    asks: list[tuple[int, str, TimeWindow]] = field(default_factory=list)
    broken_names: set[str] = field(default_factory=set)

    def fetch_at(
        self,
        stream: LiveStream,
        window: TimeWindow,
        workdir: Path,
        height: int,
        name: str = "source",
    ) -> Path:
        self.asks.append((height, name, window))
        if name in self.broken_names:
            raise ExternalServiceError("sharp download failed")
        path = workdir / f"{name}.mp4"
        path.write_bytes(b"x" * 2000)
        return path


def with_moments(**changes: object) -> AppSettings:
    return replace(AppSettings(), moments=replace(MomentsSettings(), **changes))


class TestAnalysisThenSharp:
    def test_regions_are_downloaded_small_and_only_the_kept_clips_sharp(
        self, tmp_path: Path
    ) -> None:
        quality = FakeQuality()
        world = build(tmp_path, quality=quality)
        _notes, made = scan(world, max_clips=2)
        small = [a for a in quality.asks if a[1] == "source"]
        sharp = [a for a in quality.asks if a[1] == "clip_hd"]
        assert small and all(height == 480 for height, _n, _w in small)
        assert len(sharp) == made == 2 and all(height == 1080 for height, _n, _w in sharp)
        regions = [w for _h, _n, w in small]
        for _h, _n, window in sharp:
            assert 15 <= window.duration <= 60  # the chosen seconds, not the whole region
            assert any(r.start <= window.start and window.end <= r.end for r in regions)
        sources = {r.source.name for r in world.renderer.requests}
        assert sources == {"clip_hd.mp4"}

    def test_analysis_at_full_height_downloads_nothing_twice(self, tmp_path: Path) -> None:
        quality = FakeQuality()
        world = build(tmp_path, settings=with_moments(analysis_height=1080), quality=quality)
        scan(world, max_clips=2)
        assert {name for _h, name, _w in quality.asks} == {"source"}

    def test_a_failed_sharp_download_still_renders_the_small_copy(self, tmp_path: Path) -> None:
        quality = FakeQuality(broken_names={"clip_hd"})
        world = build(tmp_path, quality=quality)
        notes, made = scan(world, max_clips=1)
        assert made == 1
        assert any("Full-quality download failed" in line for line in notes.lines)
        assert {r.source.name for r in world.renderer.requests} == {"clip.mp4"}

    def test_the_region_file_is_deleted_once_the_clip_is_cut(self, tmp_path: Path) -> None:
        world = build(tmp_path, quality=FakeQuality())
        scan(world, max_clips=1)
        names = {p.name for p in (tmp_path / "work").rglob("*") if p.is_file()}
        assert "source.mp4" not in names and "clip_hd.mp4" in names

    def test_without_quality_aware_footage_the_region_is_fetched_as_before(
        self, tmp_path: Path
    ) -> None:
        world = build(tmp_path)
        _notes, made = scan(world, max_clips=1)
        assert made == 1 and world.footage.calls


@dataclass
class PathTranscriber:
    """Records which files were transcribed."""

    files: list[str] = field(default_factory=list)

    def transcribe(self, media: Path, hint: str = "") -> Transcript:
        self.files.append(media.name)
        return Transcript((Word("trời", 0.0, 0.4), Word("ơi", 0.4, 0.8)), "vi")


class TestQuickThenFullTranscription:
    def test_regions_get_the_quick_pass_and_only_kept_clips_the_full_one(
        self, tmp_path: Path
    ) -> None:
        quick, full = PathTranscriber(), PathTranscriber()
        world = build(
            tmp_path,
            quality=FakeQuality(),
            subtitles=SubtitlePipeline(full, FakeEditor(), ProfanityFilter()),
            analysis=SubtitlePipeline(quick, NullSubtitleEditor(), None),
        )
        _notes, made = scan(world, max_clips=1)
        assert made == 1 and len(quick.files) >= 2 and set(quick.files) == {"source.mp4"}
        assert full.files == ["clip_hd.mp4"]  # the clip itself, once

    def test_without_a_quick_pass_the_full_one_is_used_for_regions(self, tmp_path: Path) -> None:
        full = PathTranscriber()
        world = build(tmp_path, subtitles=SubtitlePipeline(full, FakeEditor(), None))
        scan(world, max_clips=1)
        assert set(full.files) == {"source.mp4"}


@dataclass
class Steps:
    """The order in which the models were used, across all clips."""

    log: list[str] = field(default_factory=list)


@dataclass
class LoggingEditor(FakeEditor):
    steps: Steps = field(default_factory=Steps)

    def edit(self, transcript: Transcript, context: str) -> Transcript:
        self.steps.log.append("review")
        return transcript


@dataclass
class LoggingHooks(FakeHookWriter):
    steps: Steps = field(default_factory=Steps)

    def write(self, request: HookRequest) -> HookDecision:
        self.steps.log.append("hook")
        return super().write(request)


class TestFinishingByModel:
    def test_every_clip_is_reviewed_before_any_hook_is_written(self, tmp_path: Path) -> None:
        steps = Steps()
        world = build(
            tmp_path,
            quality=FakeQuality(),
            subtitles=SubtitlePipeline(PathTranscriber(), LoggingEditor(steps=steps), None),
            analysis=SubtitlePipeline(PathTranscriber(), NullSubtitleEditor(), None),
            hook_writer=LoggingHooks(steps=steps),
        )
        notes, made = scan(world, max_clips=2)
        assert made == 2 and steps.log == ["review", "review", "hook", "hook"]
        summary = notes.lines[-1]
        assert summary.startswith("Time per step: ")
        for step in ("quick transcription", "AI rating", "full transcription", "AI hook", "encode"):
            assert step in summary

    def test_a_clip_whose_hook_fails_is_dropped_and_the_others_are_rendered(
        self, tmp_path: Path
    ) -> None:
        world = build(tmp_path, quality=FakeQuality(), hook_writer=FakeHookWriter(fail=True))
        _notes, made = scan(world, max_clips=2)
        assert made == 0
        reasons = [why for _s, why in world.store.statuses.values() if "rendering failed" in why]
        assert len(reasons) == 2


class SlowFootage(FakeFootage):
    """Counts how many downloads run at the same moment."""

    def __init__(self, fail_first: bool = False) -> None:
        super().__init__()
        self.lock = threading.Lock()
        self.running = 0
        self.most = 0
        self.fail_first = fail_first
        self.attempts = 0
        self.gate = threading.Event()

    def fetch(self, stream: LiveStream, window: TimeWindow, workdir: Path) -> Path:
        with self.lock:
            self.running += 1
            self.most = max(self.most, self.running)
            self.attempts += 1
            first = self.attempts == 1
        try:
            if self.fail_first and first:
                raise ExternalServiceError("HTTP 403")
            self.gate.wait(timeout=0.05)  # lets a second download overlap the first
            return super().fetch(stream, window, workdir)
        finally:
            with self.lock:
                self.running -= 1


class TestParallelDownloads:
    def test_two_regions_download_at_the_same_time_and_each_is_analysed_once_it_arrived(
        self, tmp_path: Path
    ) -> None:
        footage = SlowFootage()
        world = build(tmp_path, footage=footage)
        notes, made = scan(world, max_clips=2)
        assert made == 2 and footage.most == 2
        downloads = [i for i, line in enumerate(notes.lines) if line.startswith("Downloaded")]
        rated = [i for i, line in enumerate(notes.lines) if " rated " in line]
        assert downloads and rated and min(downloads) < min(rated)  # no wait for all downloads

    def test_one_worker_downloads_one_region_at_a_time(self, tmp_path: Path) -> None:
        footage = SlowFootage()
        world = build(tmp_path, settings=with_moments(download_workers=1), footage=footage)
        scan(world, max_clips=2)
        assert footage.most == 1

    def test_a_region_that_fails_to_download_is_recorded_and_the_rest_go_on(
        self, tmp_path: Path
    ) -> None:
        footage = SlowFootage(fail_first=True)
        world = build(tmp_path, settings=with_moments(download_workers=1), footage=footage)
        notes, made = scan(world, max_clips=2)
        failed = [s for s, _why in world.store.statuses.values() if s is MomentStatus.FAILED]
        assert len(failed) == 1 and made >= 1
        assert any("failed" in line and "HTTP 403" in line for line in notes.lines)

    def test_a_cancelled_scan_stops_instead_of_waiting_for_the_downloads(
        self, tmp_path: Path
    ) -> None:
        class Cancelling(NullProgress):
            def item_done(self, stage: str) -> None:
                if stage == DOWNLOADING:
                    raise RuntimeError("cancelled")

        world = build(tmp_path, footage=SlowFootage())
        with use_progress(Cancelling()), pytest.raises(RuntimeError, match="cancelled"):
            world.scanner.scan("https://youtu.be/vod", 2)


def test_the_notes_helper_still_collects_lines() -> None:
    notes = Notes()
    notes.note("x")
    assert notes.lines == ["x"]


class GatedChat:
    """A chat replay that only finishes after the first region has been downloaded."""

    def __init__(self, messages: list[ChatMessage], gate: threading.Event) -> None:
        self._messages = messages
        self._gate = gate

    def messages(
        self, stream: LiveStream, stop: threading.Event | None = None
    ) -> Iterator[ChatMessage]:
        self._gate.wait(timeout=5)
        yield from self._messages


class GateFootage(FakeFootage):
    def __init__(self, gate: threading.Event) -> None:
        super().__init__()
        self._gate = gate

    def fetch(self, stream: LiveStream, window: TimeWindow, workdir: Path) -> Path:
        path = super().fetch(stream, window, workdir)
        self._gate.set()  # the chat is "in" once the first early region is here
        return path


class TestWhileTheChatLoads:
    def test_early_regions_are_prepared_while_the_chat_loads_and_rated_with_it(
        self, tmp_path: Path
    ) -> None:
        gate = threading.Event()
        chat = chat_burst(0, 120, 0.5) + chat_burst(120, 10, 8.0, "vãi đỉnh =))")
        world = build(tmp_path, footage=GateFootage(gate), replay=GatedChat(chat, gate))
        notes, made = scan(world, max_clips=2)
        assert made == 2
        assert any(line.startswith("While the chat replay loads") for line in notes.lines)
        assert any("ready before the chat replay was in" in line for line in notes.lines)
        # every region is rated with its chat known: none was judged while the chat was loading
        seen = world.judge.seen
        assert seen and all(any(e.startswith("chat gấp") for e in r.evidence) for r in seen)
        windows = sorted(world.footage.calls, key=lambda w: w.start)
        assert all(a.end <= b.start for a, b in pairwise(windows))  # nothing downloaded twice

    def test_without_a_chat_replay_there_is_no_early_pass(self, tmp_path: Path) -> None:
        world = build(tmp_path, metadata=video(was_live=False))
        notes, _made = scan(world, max_clips=1)
        assert not any(line.startswith("While the chat replay loads") for line in notes.lines)


@dataclass
class HeardSource:
    """A speech source that heard the whole video (one word a minute) and points at nothing."""

    name: SourceName = SourceName.SPEECH

    def collect(self, context: ScanContext) -> SourceSignal:
        words = tuple(Word(f"w{i}", i * 60.0, i * 60.0 + 0.5) for i in range(60))
        context.heard.append(Transcript(words, "vi"))
        return SourceSignal(self.name, note="nothing")


class TestTheWholeVideoSpeech:
    def test_regions_are_cut_from_the_speech_already_heard_not_transcribed_again(
        self, tmp_path: Path
    ) -> None:
        quick, full = PathTranscriber(), PathTranscriber()
        world = build(
            tmp_path,
            video(was_live=False),
            quality=FakeQuality(),
            subtitles=SubtitlePipeline(full, FakeEditor(), ProfanityFilter()),
            analysis=SubtitlePipeline(quick, NullSubtitleEditor(), None),
            sources=(HeardSource(),),
        )
        _notes, made = scan(world, max_clips=1)
        assert made == 1 and quick.files == []  # no region went through Whisper
        assert full.files == ["clip_hd.mp4"]  # the kept clip still gets the full pass
        heard = [r.transcript for r in world.trimmer.requests]
        assert heard and all(w.text.startswith("w") for t in heard for w in t.words)
