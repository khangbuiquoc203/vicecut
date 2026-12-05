"""What the streamer says points at moments when a video has no chat: the speech is cut into chunks
for the AI, and the lines it picks become peaks."""

from __future__ import annotations

import pytest

from vicecut.domain.errors import DomainError
from vicecut.domain.speech_moments import (
    MIN_PICK_SCORE,
    SpeechPick,
    numbered_lines,
    speech_chunks,
    speech_peaks,
)
from vicecut.domain.transcript_lines import SpokenLine


def line(start: float, text: str = "câu nói") -> SpokenLine:
    return SpokenLine(start, start + 2.0, text)


def test_the_speech_is_cut_into_chunks_of_about_the_same_length() -> None:
    lines = [line(t) for t in (0, 100, 239, 240, 250, 600)]
    chunks = speech_chunks(lines, 240)
    assert [[ln.start for ln in c] for c in chunks] == [[0, 100, 239], [240, 250], [600]]
    assert speech_chunks([], 240) == []


def test_lines_are_numbered_with_their_time_in_the_video() -> None:
    rows = numbered_lines([line(65, "Ối dồi ôi"), line(3725, "Chạy đi")])
    assert rows == ["#0 [1:05] Ối dồi ôi", "#1 [1:02:05] Chạy đi"]


def test_the_picked_lines_become_peaks_strong_as_their_score() -> None:
    chunk = [line(100, "bình thường"), line(110, "Ối ối chết rồi"), line(130, "đi tiếp")]
    picks = [SpeechPick(1, 9, "hoảng loạn"), SpeechPick(2, MIN_PICK_SCORE - 1, "nhạt")]
    picks.append(SpeechPick(7, 10, "không có dòng này"))
    (peak,) = speech_peaks(chunk, picks)
    assert peak.center_s == 110 and peak.strength == pytest.approx(0.9)
    assert peak.detail["score"] == 9


def test_two_picks_on_the_same_line_count_once_the_stronger() -> None:
    chunk = [line(10)]
    (peak,) = speech_peaks(chunk, [SpeechPick(0, 6, "a"), SpeechPick(0, 8, "b")])
    assert peak.strength == pytest.approx(0.8)


@pytest.mark.parametrize("index, score", [(-1, 5), (0, 11), (0, -1)])
def test_a_pick_is_a_line_and_a_ten_point_score(index: int, score: int) -> None:
    with pytest.raises(DomainError):
        SpeechPick(index, score, "")
