"""Real progress sources translated into the sink: yt-dlp hook, ffmpeg -progress, faster-whisper,
chat replay, the VOD scan and the live board."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

import pytest

from tests.fakes import FakeClock
from vicecut.adapters.media.ffmpeg_progress import FfmpegProgressParser
from vicecut.adapters.media.transcriber import _report_segment
from vicecut.adapters.youtube.progress import YtDlpProgress
from vicecut.application.live_board import LiveBoard
from vicecut.application.moment_sources import _Recorder
from vicecut.application.progress import NullProgress, video_time
from vicecut.domain.models import Channel, ChatMessage, LiveStream
from vicecut.domain.progress import (
    BYTES_DONE,
    BYTES_PER_S,
    BYTES_TOTAL,
    MESSAGES,
    SECONDS_DONE,
    SECONDS_TOTAL,
    ItemStatus,
    Metrics,
)
from vicecut.domain.video import VideoMetadata


@dataclass
class RecordingSink(NullProgress):
    calls: list[tuple[str, object]] = field(default_factory=list)

    def enter(self, stage: str, detail: str = "") -> None:
        self.calls.append(("enter", stage))

    def update(
        self,
        fraction: float | None = None,
        detail: str | None = None,
        metrics: Metrics | None = None,
    ) -> None:
        self.calls.append(("update", (fraction, detail, dict(metrics or {}))))

    def complete(self, stage: str) -> None:
        self.calls.append(("complete", stage))

    def note(self, message: str) -> None:
        self.calls.append(("note", message))

    def item(
        self, key: str, status: ItemStatus, label: str | None = None, reason: str | None = None
    ) -> None:
        self.calls.append(("item", (key, status)))

    def updates(self) -> list[tuple[float | None, str | None, dict[str, float]]]:
        return [c[1] for c in self.calls if c[0] == "update"]  # type: ignore[misc]


class TestYtDlpHook:
    def test_bytes_speed_and_fraction(self) -> None:
        sink = RecordingSink()
        hook = YtDlpProgress(sink, "the video section")
        hook(
            {
                "status": "downloading",
                "downloaded_bytes": 312_400_000,
                "total_bytes": 820_000_000,
                "speed": 6_100_000.0,
                "eta": 83,
            }
        )
        fraction, detail, metrics = sink.updates()[0]
        assert fraction == pytest.approx(312.4 / 820.0)
        assert detail == "Downloading the video section"
        assert metrics == {
            BYTES_DONE: 312_400_000.0,
            BYTES_TOTAL: 820_000_000.0,
            BYTES_PER_S: 6_100_000.0,
        }

    def test_estimated_total_and_fragment_fallback(self) -> None:
        sink = RecordingSink()
        hook = YtDlpProgress(sink, "x")
        hook({"status": "downloading", "downloaded_bytes": 50, "total_bytes_estimate": 200})
        hook(
            {
                "status": "downloading",
                "downloaded_bytes": 9,
                "fragment_index": 3,
                "fragment_count": 12,
            }
        )
        assert sink.updates()[0][0] == pytest.approx(0.25)
        assert sink.updates()[1][0] == pytest.approx(0.25)  # 3 of 12 fragments
        assert BYTES_TOTAL not in sink.updates()[1][2]  # unknown total: not invented

    def test_files_that_finished_are_added_up(self) -> None:
        sink = RecordingSink()
        hook = YtDlpProgress(sink, "x")
        hook({"status": "finished", "downloaded_bytes": 100, "total_bytes": 100})
        hook({"status": "downloading", "downloaded_bytes": 50, "total_bytes": 100})
        fraction, _detail, metrics = sink.updates()[0]
        assert metrics[BYTES_DONE] == 150 and metrics[BYTES_TOTAL] == 200
        assert fraction == pytest.approx(0.75)

    def test_unknown_events_and_garbage_values_are_ignored(self) -> None:
        sink = RecordingSink()
        hook = YtDlpProgress(sink, "x")
        hook({"status": "error"})
        hook({"status": "downloading", "downloaded_bytes": "lots", "speed": None})
        assert sink.updates() == [(None, "Downloading x", {BYTES_DONE: 0.0})]


FFMPEG_OUTPUT = """\
frame=120
fps=60.0
out_time_us=2000000
out_time=00:00:02.000000
speed=2.4x
progress=continue
frame=240
out_time_us=N/A
speed=N/A
progress=continue
frame=480
out_time_us=8000000
speed= 3.1x
progress=end
"""


class TestFfmpegProgress:
    def test_samples_come_at_the_end_of_each_block(self) -> None:
        parser = FfmpegProgressParser()
        samples = [s for line in FFMPEG_OUTPUT.splitlines() if (s := parser.feed(line))]
        assert [(s.out_time_s, s.speed_x) for s in samples] == [(2.0, 2.4), (8.0, 3.1)]

    def test_total_size_is_read_when_ffmpeg_prints_it(self) -> None:
        parser = FfmpegProgressParser()
        lines = ["out_time_us=1000000", "total_size=123456", "progress=continue"]
        samples = [s for line in lines if (s := parser.feed(line))]
        assert samples[0].total_size == 123456

    def test_noise_and_partial_lines_are_harmless(self) -> None:
        parser = FfmpegProgressParser()
        for line in ("", "garbage", "=", "out_time_us=abc", "progress=continue"):
            assert parser.feed(line) is None


class TestWhisperProgress:
    def test_segment_end_against_the_media_duration(self) -> None:
        sink = RecordingSink()
        _report_segment(sink, 12.0, 48.0)
        _report_segment(sink, 60.0, 48.0)  # past the end: clamped
        _report_segment(sink, 5.0, 0.0)  # unknown duration: nothing reported
        assert sink.updates() == [
            (0.25, None, {SECONDS_DONE: 12.0, SECONDS_TOTAL: 48.0}),
            (1.0, None, {SECONDS_DONE: 60.0, SECONDS_TOTAL: 48.0}),
        ]


def chat(count: int) -> Iterable[ChatMessage]:
    return (ChatMessage(t=float(i), author="a", text="x") for i in range(count))


class TestChatRecorder:
    VIDEO = VideoMetadata(
        LiveStream("v", Channel("c", "@c", "C"), "T", False, duration_s=1000.0), was_live=True
    )

    def test_reports_messages_and_position_and_switches_stage(self) -> None:
        sink, kept = RecordingSink(), []
        recorder = _Recorder(self.VIDEO, sink, kept)
        assert len(list(recorder.watch(chat(450)))) == 450 and len(kept) == 450
        assert sink.calls[:2] == [("complete", "chat_replay"), ("enter", "detecting")]
        first = sink.updates()[0]
        assert first[0] == pytest.approx(199 / 1000)
        assert first[2][MESSAGES] == 200 and first[2][SECONDS_TOTAL] == 1000.0

    def test_without_a_known_duration_the_fraction_stays_unknown(self) -> None:
        sink = RecordingSink()
        video = VideoMetadata(LiveStream("v", Channel("c", "@c", "C"), "T", False))
        list(_Recorder(video, sink, []).watch(chat(200)))
        assert sink.updates()[0][0] is None
        assert SECONDS_TOTAL not in sink.updates()[0][2]

    def test_an_empty_replay_still_moves_to_the_next_stage(self) -> None:
        sink = RecordingSink()
        list(_Recorder(self.VIDEO, sink, []).watch(chat(0)))
        assert [c for c in sink.calls if c[0] in ("complete", "enter")] == [
            ("complete", "chat_replay"),
            ("enter", "detecting"),
        ]


def test_video_time_formats_positions() -> None:
    assert (
        video_time(129) == "02:09" and video_time(3729) == "1:02:09" and video_time(-5) == "00:00"
    )


class TestLiveActivity:
    def test_chat_rate_covers_the_last_minute_and_buffer_is_kept(self) -> None:
        clock = FakeClock()
        board = LiveBoard(clock)
        board.started(LiveStream("v", Channel("c", "@c", "C"), "T", True, 10))
        for _ in range(30):
            board.chat_message("v")
        clock.advance(seconds=30)
        for _ in range(10):
            board.chat_message("v")
        board.buffer_measured("v", 123_456_789)
        (session,) = board.snapshot()
        assert session.chat_per_min == 40 and session.buffer_bytes == 123_456_789
        clock.advance(seconds=45)  # the first 30 are older than a minute now
        assert board.snapshot()[0].chat_per_min == 10
        board.ended("v")
        assert board.snapshot() == ()

    def test_unknown_session_is_ignored(self) -> None:
        board = LiveBoard(FakeClock())
        board.buffer_measured("nope", 5)
        board.chat_message("nope")
        assert board.snapshot() == ()
