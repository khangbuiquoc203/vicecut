from pathlib import Path

import pytest

from tests.fakes import make_stream
from tests.unit.engine.recorder_fakes import FakeRunner, make_run
from vicecut.adapters.youtube.recorder import RecorderSettings, RingBufferFootage
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import TimeWindow

STREAM = make_stream("live1", live=True)


class FakeTime:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def footage(tmp_path: Path, wait_s: float = 0.0, latency_s: float = 0.0) -> tuple:
    settings = RecorderSettings(tmp_path / "rec", wait_for_footage_s=wait_s, latency_s=latency_s)
    runner, time = FakeRunner(), FakeTime()
    return RingBufferFootage(settings, runner, time.sleep, time.monotonic), runner, time


def concat_files(tmp_path: Path) -> list[str]:
    text = (tmp_path / "work" / "concat.txt").read_text(encoding="utf-8")
    return [line.split("'")[1] for line in text.splitlines()]


def test_cuts_window_within_one_run(tmp_path: Path) -> None:
    source, runner, _ = footage(tmp_path)
    run = make_run(tmp_path / "rec" / "live1", 1000.0, [(500, 510), (510, 520), (520, 530)])
    (tmp_path / "work").mkdir()
    out = source.fetch(STREAM, TimeWindow(1012, 1018), tmp_path / "work")
    assert out == tmp_path / "work" / "source.mp4"
    assert concat_files(tmp_path) == [str((run / "seg_000001.ts").resolve())]
    args = runner.ran[0]
    assert args[args.index("-ss") + 1] == "2.000"
    assert args[args.index("-t") + 1] == "6.000"


def test_stitches_segments_across_runs_by_wall_clock(tmp_path: Path) -> None:
    source, runner, _ = footage(tmp_path, latency_s=1.0)
    first = make_run(tmp_path / "rec" / "live1", 1000.0, [(0, 10), (10, 20)])
    second = make_run(tmp_path / "rec" / "live1", 1020.0, [(8000, 8010), (8010, 8020)])
    (tmp_path / "work").mkdir()
    source.fetch(STREAM, TimeWindow(1016, 1031), tmp_path / "work")
    assert concat_files(tmp_path) == [
        str((first / "seg_000001.ts").resolve()),
        str((second / "seg_000000.ts").resolve()),
    ]
    args = runner.ran[0]
    assert args[args.index("-ss") + 1] == "5.000"


def test_skips_pruned_segment_files(tmp_path: Path) -> None:
    source, _, _ = footage(tmp_path)
    run = make_run(tmp_path / "rec" / "live1", 1000.0, [(0, 10), (10, 20)])
    (run / "seg_000000.ts").unlink()
    (tmp_path / "work").mkdir()
    source.fetch(STREAM, TimeWindow(1005, 1015), tmp_path / "work")
    assert concat_files(tmp_path) == [str((run / "seg_000001.ts").resolve())]


def test_waits_for_footage_with_injected_clock(tmp_path: Path) -> None:
    source, _, time = footage(tmp_path, wait_s=5.0)
    make_run(tmp_path / "rec" / "live1", 1000.0, [(0, 10)])
    (tmp_path / "work").mkdir()
    source.fetch(STREAM, TimeWindow(1005, 1030), tmp_path / "work")
    assert time.sleeps == [2.0, 2.0, 2.0]


def test_not_recorded_stream_fails_fast(tmp_path: Path) -> None:
    source, _, time = footage(tmp_path, wait_s=60.0)
    with pytest.raises(ExternalServiceError, match="not recorded"):
        source.fetch(STREAM, TimeWindow(0, 10), tmp_path)
    assert time.sleeps == []


def test_window_outside_recording_fails(tmp_path: Path) -> None:
    source, _, _ = footage(tmp_path)
    make_run(tmp_path / "rec" / "live1", 1000.0, [(0, 10)])
    with pytest.raises(ExternalServiceError, match="no recorded footage"):
        source.fetch(STREAM, TimeWindow(5000, 5010), tmp_path)
