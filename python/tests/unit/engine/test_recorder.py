import json
from pathlib import Path

import pytest

from tests.fakes import FakeClock, make_stream
from tests.unit.engine.recorder_fakes import FakeResolver, FakeRunner, make_run
from vicecut.adapters.youtube.recorder import (
    META_FILE,
    RecorderSettings,
    SegmentRecorder,
)
from vicecut.adapters.youtube.recorder_runs import list_runs, stitched_timeline
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.retry import RetryPolicy

STREAM = make_stream("live1", live=True)
POLICY = RetryPolicy(base_delay_s=10, multiplier=2, max_delay_s=60, max_attempts=3, jitter=0)


class Rig:
    def __init__(self, tmp_path: Path, failures: int = 0, retention_s: int = 900) -> None:
        self.clock = FakeClock()
        self.runner = FakeRunner()
        self.resolver = FakeResolver(failures)
        self.settings = RecorderSettings(tmp_path / "rec", retention_s=retention_s, retry=POLICY)
        self.recorder = SegmentRecorder(self.settings, self.runner, self.resolver, self.clock)
        self.video_dir = self.settings.root / STREAM.video_id

    def run_dirs(self) -> list[str]:
        return sorted(p.name for p in self.video_dir.iterdir())


def epoch(clock: FakeClock) -> str:
    return str(int(clock.now().timestamp()))


class TestStartStop:
    def test_start_records_into_a_run_directory(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.start(STREAM)
        run_dir = rig.video_dir / epoch(rig.clock)
        meta = json.loads((run_dir / META_FILE).read_text(encoding="utf-8"))
        assert meta == {"started_at": rig.clock.now().timestamp(), "video_id": "live1"}
        args, log_file = rig.runner.spawned[0]
        assert log_file == run_dir / "ffmpeg.log"
        assert str(run_dir / "segments.csv") in args
        assert args[-1] == str(run_dir / "seg_%06d.ts")
        assert "https://hls.example/live1/1.m3u8" in args

    def test_start_propagates_resolve_failure(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path, failures=1)
        with pytest.raises(ExternalServiceError):
            rig.recorder.start(STREAM)
        rig.recorder.watch(STREAM.video_id)
        assert rig.runner.spawned == []

    def test_stop_terminates_and_forgets(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.start(STREAM)
        rig.recorder.stop(STREAM)
        assert rig.runner.processes[0].terminated
        rig.runner.processes[0].exit_code = 1
        rig.recorder.watch(STREAM.video_id)
        assert len(rig.runner.spawned) == 1
        rig.recorder.stop(STREAM)  # second stop is a no-op

    def test_stop_kills_a_hanging_ffmpeg(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.start(STREAM)
        rig.runner.processes[0].hangs = True
        rig.recorder.stop(STREAM)
        assert rig.runner.processes[0].killed

    def test_restart_of_same_stream_replaces_previous_process(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.start(STREAM)
        rig.clock.advance(seconds=5)
        rig.recorder.start(STREAM)
        assert rig.runner.processes[0].terminated
        assert len(rig.run_dirs()) == 2


class TestWatchdog:
    def test_alive_process_is_left_alone(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.start(STREAM)
        rig.recorder.watch(STREAM.video_id)
        assert len(rig.runner.spawned) == 1

    def test_dead_ffmpeg_is_restarted_into_a_new_run(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.start(STREAM)
        first = epoch(rig.clock)
        rig.runner.processes[0].exit_code = 1  # HLS URL expired
        rig.clock.advance(seconds=30)
        rig.recorder.watch(STREAM.video_id)
        assert rig.resolver.calls == 2
        assert rig.run_dirs() == sorted([first, epoch(rig.clock)])
        assert "https://hls.example/live1/2.m3u8" in rig.runner.spawned[1][0]

    def test_same_second_restart_gets_a_distinct_run_directory(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.start(STREAM)
        rig.runner.processes[0].exit_code = 1
        rig.recorder.watch(STREAM.video_id)
        assert len(rig.run_dirs()) == 2

    def test_resolve_failures_back_off_then_recover(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.start(STREAM)
        rig.resolver.failures = 3  # calls 2 and 3 fail
        rig.runner.processes[0].exit_code = 1
        rig.recorder.watch(STREAM.video_id)  # attempt 1 (fails), retry after 10 s
        rig.clock.advance(seconds=5)
        rig.recorder.watch(STREAM.video_id)  # still backing off
        assert rig.resolver.calls == 2
        rig.clock.advance(seconds=5)
        rig.recorder.watch(STREAM.video_id)  # attempt 2 (fails), retry after 20 s
        rig.clock.advance(seconds=20)
        rig.recorder.watch(STREAM.video_id)  # attempt 3 succeeds
        assert rig.resolver.calls == 4
        assert len(rig.runner.spawned) == 2

    def test_healthy_tick_resets_backoff(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.start(STREAM)
        for n in range(1, 6):
            rig.runner.processes[-1].exit_code = 1
            rig.recorder.watch(STREAM.video_id)  # restart
            rig.recorder.watch(STREAM.video_id)  # alive → reset
            rig.clock.advance(seconds=1)
            assert len(rig.runner.spawned) == n + 1

    def test_gives_up_after_max_attempts(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.start(STREAM)
        rig.resolver.failures = 100
        rig.runner.processes[0].exit_code = 0  # stream ended
        for _ in range(10):
            rig.recorder.watch(STREAM.video_id)
            rig.clock.advance(seconds=120)
        assert rig.resolver.calls == 1 + POLICY.max_attempts
        rig.recorder.stop(STREAM)  # nothing left to stop

    def test_stop_during_re_resolve_does_not_leak_ffmpeg(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.start(STREAM)
        rig.runner.processes[0].exit_code = 1
        rig.resolver.on_call = lambda: rig.recorder.stop(STREAM)  # a concurrent stop()
        rig.recorder.watch(STREAM.video_id)
        assert len(rig.runner.spawned) == 1

    def test_watch_unknown_stream_is_a_no_op(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.watch("nope")
        assert rig.runner.spawned == []


class TestPrune:
    def test_prunes_segments_across_runs_and_removes_expired_runs(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path, retention_s=30)
        old = make_run(rig.video_dir, 1000.0, [(500, 510), (510, 520)])
        mid = make_run(rig.video_dir, 1030.0, [(0, 10), (10, 20)])
        new = make_run(rig.video_dir, 1060.0, [(7000, 7010), (7010, 7020)])
        rig.recorder.prune(STREAM.video_id)
        assert not old.exists()  # every segment ended before 1080 - 30
        assert not (mid / "seg_000000.ts").exists()  # ends 1040 < 1050
        assert (mid / "seg_000001.ts").exists()  # ends 1050, kept
        assert (new / "seg_000000.ts").exists()

    def test_newest_run_directory_is_never_removed(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path, retention_s=5)
        old = make_run(rig.video_dir, 1000.0, [(0, 10), (10, 100)])
        new = make_run(rig.video_dir, 2000.0, [])
        rig.recorder.prune(STREAM.video_id)
        assert new.exists()
        assert old.exists()
        assert not (old / "seg_000000.ts").exists()

    def test_prune_without_recording_is_a_no_op(self, tmp_path: Path) -> None:
        Rig(tmp_path).recorder.prune(STREAM.video_id)

    def test_maintain_watches_and_prunes(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path, retention_s=5)
        rig.recorder.start(STREAM)
        rig.runner.processes[0].exit_code = 1
        rig.recorder.maintain(STREAM.video_id)
        assert len(rig.runner.spawned) == 2


class TestRunLayout:
    def test_timeline_stitches_runs_on_wall_clock(self, tmp_path: Path) -> None:
        video_dir = tmp_path / "v"
        make_run(video_dir, 2000.0, [(9000, 9010)])
        make_run(video_dir, 1000.0, [(100, 110), (110, 120)])
        (video_dir / "stray.txt").write_text("x", encoding="utf-8")
        (video_dir / "no-meta").mkdir()
        timeline = stitched_timeline(list_runs(video_dir))
        assert [(s.start, s.end) for s in timeline] == [(1000, 1010), (1010, 1020), (2000, 2010)]

    def test_missing_video_dir_has_no_runs(self, tmp_path: Path) -> None:
        assert list_runs(tmp_path / "missing") == []


class TestRecordingFiles:
    def test_lists_recordings_with_size_and_last_activity(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        make_run(rig.video_dir, 1000.0, [(0, 10), (10, 20)])
        (rig.settings.root / "stray.txt").write_text("x", encoding="utf-8")
        [recording] = rig.recorder.recordings()
        assert recording.video_id == "live1"
        assert recording.size_bytes > 20
        assert recording.last_activity_at.tzinfo is not None

    def test_no_root_means_no_recordings(self, tmp_path: Path) -> None:
        assert Rig(tmp_path).recorder.recordings() == []

    def test_deletes_finished_recording(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        make_run(rig.video_dir, 1000.0, [(0, 10)])
        rig.recorder.delete_recording("live1")
        assert not rig.video_dir.exists()

    def test_refuses_to_delete_active_recording(self, tmp_path: Path) -> None:
        rig = Rig(tmp_path)
        rig.recorder.start(STREAM)
        with pytest.raises(ExternalServiceError):
            rig.recorder.delete_recording("live1")

    @pytest.mark.parametrize("video_id", ["..", "a/b", "", "missing"])
    def test_refuses_bad_or_unknown_ids(self, tmp_path: Path, video_id: str) -> None:
        rig = Rig(tmp_path)
        rig.settings.root.mkdir(parents=True)
        with pytest.raises(ExternalServiceError):
            rig.recorder.delete_recording(video_id)
