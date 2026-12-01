"""The streamer's face is the one that stays put across the frames."""

from __future__ import annotations

from vicecut.adapters.media.layouts import Rect
from vicecut.adapters.media.steady_face import steady_face

CAM = Rect(1695, 320, 100, 130)
GAME_CLOSE_UP = Rect(45, 220, 387, 466)


def near(rect: Rect, dx: int) -> Rect:
    return Rect(rect.x + dx, rect.y - dx, rect.w + dx, rect.h)


class TestSteadyFace:
    def test_a_large_face_in_one_frame_loses_to_the_webcam_in_every_frame(self) -> None:
        frames = [[CAM], [GAME_CLOSE_UP, near(CAM, 4)], [near(CAM, -3)]]
        face = steady_face(frames)
        assert face is not None and abs(face.cx - CAM.cx) < 5 and abs(face.cy - CAM.cy) < 5

    def test_a_face_seen_too_rarely_is_no_face(self) -> None:
        assert steady_face([[CAM], [], [], [], []]) is None
        assert steady_face([]) is None

    def test_of_two_faces_seen_as_often_the_larger_one_wins(self) -> None:
        small = Rect(100, 900, 40, 40)
        assert steady_face([[small, CAM], [CAM, small]]) == CAM
