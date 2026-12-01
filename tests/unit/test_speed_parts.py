"""The pieces that make a scan fast: work in completion order, background sources, GPU encoding."""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from tests.unit.test_vod_regions import Notes, StaticSettings, video
from vicecut.adapters.media import encoders
from vicecut.adapters.media.encoders import (
    EncoderChain,
    VideoEncoder,
    gpu_encoding_works,
    nvenc,
    x264,
)
from vicecut.application.moment_plan import CompositeMomentSource
from vicecut.application.moment_sources import ScanContext
from vicecut.application.parallel import in_completion_order
from vicecut.application.progress import current_progress, use_progress
from vicecut.application.step_times import StepTimes, timed, use_step_times
from vicecut.bootstrap.ffmpeg_path import use_ffmpeg_dir
from vicecut.domain.errors import ConfigError, ExternalServiceError, RenderError
from vicecut.domain.signals import SignalPeak, SourceName, SourceSignal


class TestCompletionOrder:
    def test_one_worker_runs_in_order_in_the_callers_thread(self) -> None:
        notes = Notes()
        with use_progress(notes):
            pairs = list(in_completion_order([1, 2, 3], lambda n: (n * 2, current_progress()), 1))
        assert [(n, doubled) for n, (doubled, _) in pairs] == [(1, 2), (2, 4), (3, 6)]
        assert all(sink is notes for _n, (_d, sink) in pairs)

    def test_several_workers_return_everything_without_the_callers_progress(self) -> None:
        notes = Notes()
        with use_progress(notes):
            pairs = list(in_completion_order([1, 2, 3, 4], lambda n: (n, current_progress()), 3))
        assert sorted(n for n, _ in pairs) == [1, 2, 3, 4]
        assert all(sink is not notes for _n, (_v, sink) in pairs)

    def test_a_slow_item_does_not_hold_back_a_quick_one(self) -> None:
        release = threading.Event()

        def work(name: str) -> str:
            if name == "slow":
                release.wait(timeout=2)
            return name

        order = []
        for name, _result in in_completion_order(["slow", "quick"], work, 2):
            order.append(name)
            release.set()
        assert order == ["quick", "slow"]

    def test_stopping_early_does_not_start_the_rest(self) -> None:
        started: list[int] = []
        gate = threading.Event()

        def work(n: int) -> int:
            started.append(n)
            gate.wait(timeout=0.2)
            return n

        iterator = in_completion_order(list(range(10)), work, 2)
        next(iterator)
        iterator.close()
        gate.set()
        assert len(started) < 10


class TestEncoderChain:
    def test_the_gpu_encoder_is_tried_first_and_dropped_after_a_failure(self) -> None:
        chain = EncoderChain(nvenc(20), x264("veryfast", 20))
        used: list[str] = []

        def run(encoder: VideoEncoder) -> None:
            used.append(encoder.name)
            if encoder.name == "h264_nvenc":
                raise RenderError("No NVENC capable devices found")

        assert chain.encode(run).name == "libx264"
        assert chain.encode(run).name == "libx264"
        assert used == ["h264_nvenc", "libx264", "libx264"]

    def test_the_last_encoder_failing_is_the_callers_error(self) -> None:
        chain = EncoderChain(x264("veryfast", 20), x264("veryfast", 20))

        def run(encoder: VideoEncoder) -> None:
            raise RenderError("disk full")

        with pytest.raises(RenderError, match="disk full"):
            chain.encode(run)

    def test_arguments(self) -> None:
        assert nvenc(20).args[:2] == ("-c:v", "h264_nvenc") and "26" in nvenc(20).args
        assert x264("fast", 18).args == ("-c:v", "libx264", "-preset", "fast", "-crf", "18")


@dataclass
class ProbeRunner:
    error: bool
    calls: list[list[str]] = field(default_factory=list)

    def capture(self, args: list[str], timeout_s: float = 0) -> str:
        self.calls.append(args)
        if self.error:
            raise RenderError("Unknown encoder 'h264_nvenc'")
        return ""


@pytest.mark.parametrize("error", [True, False])
def test_the_gpu_probe_runs_once_per_process(monkeypatch: pytest.MonkeyPatch, error: bool) -> None:
    monkeypatch.setattr(encoders, "_works", {})
    runner = ProbeRunner(error)
    assert gpu_encoding_works(runner) is not error  # type: ignore[arg-type]  # a test fake
    assert gpu_encoding_works(runner) is not error  # type: ignore[arg-type]
    assert len(runner.calls) == 1 and "h264_nvenc" in runner.calls[0]


class NoFfmpeg:
    calls = 0

    def capture(self, args: list[str], timeout_s: float = 0) -> str:
        NoFfmpeg.calls += 1
        raise ConfigError("'ffmpeg' not found on PATH; install ffmpeg")


def test_without_ffmpeg_the_probe_says_no_and_asks_again(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(encoders, "_works", {})
    runner = NoFfmpeg()
    assert gpu_encoding_works(runner) is False  # type: ignore[arg-type]  # a test fake
    assert gpu_encoding_works(runner) is False  # type: ignore[arg-type]
    assert NoFfmpeg.calls == 2  # not remembered: ffmpeg may be installed meanwhile


class _Chat:
    name = SourceName.CHAT

    def __init__(self, other_started: threading.Event) -> None:
        self._other = other_started

    def collect(self, context: ScanContext) -> SourceSignal:
        overlapped = self._other.wait(timeout=2)  # only set if loudness runs at the same time
        return SourceSignal(self.name, (SignalPeak(1800.0, 1.0 if overlapped else 0.1),))


class _Loudness:
    name = SourceName.LOUDNESS

    def __init__(self, started: threading.Event, fail: bool = False) -> None:
        self._started = started
        self._fail = fail

    def collect(self, context: ScanContext) -> SourceSignal:
        self._started.set()
        current_progress().note("Audio track: 45.0 MB downloaded")
        if self._fail:
            raise ExternalServiceError("HTTP 403")
        return SourceSignal(self.name, (SignalPeak(1700.0, 0.8),))


class TestBackgroundSources:
    def test_the_audio_is_measured_while_the_chat_is_read(self) -> None:
        started = threading.Event()
        composite = CompositeMomentSource([_Loudness(started), _Chat(started)], StaticSettings())
        notes = Notes()
        with use_progress(notes):
            plan = composite.plan(video(heatmap=False), max_clips=2)
        chat = next(s for s in plan.signals if s.source is SourceName.CHAT)
        assert chat.peaks[0].strength == 1.0  # it saw the loudness source running
        assert [s.source for s in plan.signals] == [SourceName.CHAT, SourceName.LOUDNESS]
        assert "Audio track: 45.0 MB downloaded" in notes.lines  # written by the caller
        assert "loudness: 1 peak(s)" in notes.lines

    def test_a_failing_background_source_is_skipped_with_its_reason(self) -> None:
        started = threading.Event()
        composite = CompositeMomentSource(
            [_Loudness(started, fail=True), _Chat(started)], StaticSettings()
        )
        notes = Notes()
        with use_progress(notes):
            plan = composite.plan(video(heatmap=False), max_clips=2)
        loud = next(s for s in plan.signals if s.source is SourceName.LOUDNESS)
        assert not loud.peaks and "HTTP 403" in loud.note
        assert any(line.startswith("loudness: skipped") for line in notes.lines)


class TestStepTimes:
    def test_steps_are_summed_counted_and_kept_in_order(self) -> None:
        ticks = iter([0.0, 2.0, 10.0, 13.5, 20.0, 21.0])
        times = StepTimes(clock=lambda: next(ticks))
        with use_step_times(times):
            with timed("download"):
                pass
            with timed("transcription"):
                pass
            with timed("download"):
                pass
        assert times.totals() == {"download": (3.0, 2), "transcription": (3.5, 1)}
        assert times.summary() == "Time per step: download 3.0 s (2×) · transcription 3.5 s"

    def test_nothing_is_measured_outside_a_scan_and_errors_still_count(self) -> None:
        with timed("ignored"):
            pass
        times = StepTimes(clock=iter([0.0, 1.5]).__next__)
        with use_step_times(times), pytest.raises(RenderError), timed("encode"):
            raise RenderError("boom")
        assert times.totals() == {"encode": (1.5, 1)}
        assert StepTimes().summary() == "Time per step: nothing measured"

    def test_worker_threads_add_to_the_callers_times(self) -> None:
        times = StepTimes()

        def work(n: int) -> int:
            with timed("work"):
                return n

        with use_step_times(times):
            list(in_completion_order([1, 2, 3], work, 3))
        assert times.totals()["work"][1] == 3


class TestFfmpegDir:
    def test_nothing_chosen_leaves_the_path_alone(self) -> None:
        environ = {"PATH": "C:\bin"}
        assert use_ffmpeg_dir("", environ) is None and environ["PATH"] == "C:\bin"

    def test_the_chosen_folder_goes_first_once(self, tmp_path: Path) -> None:
        (tmp_path / "ffmpeg.exe").write_bytes(b"")
        environ = {"PATH": "C:\bin"}
        assert use_ffmpeg_dir(str(tmp_path), environ) == tmp_path
        use_ffmpeg_dir(str(tmp_path), environ)
        assert environ["PATH"] == f"{tmp_path}{os.pathsep}C:\bin"

    def test_the_environment_wins_and_a_folder_without_ffmpeg_is_refused(
        self, tmp_path: Path
    ) -> None:
        environ = {"PATH": "", "VICECUT_FFMPEG_DIR": str(tmp_path)}
        with pytest.raises(ConfigError, match="no ffmpeg"):
            use_ffmpeg_dir(r"C:\elsewhere", environ)
