"""Where the streamer's webcam is on screen, and what the picture of a clip shows."""

from __future__ import annotations

import pytest

from vicecut.domain.errors import DomainError
from vicecut.domain.screen import MIN_GAME_CONFIDENCE, SceneReport, ScreenArea, Webcam


class TestScreenArea:
    def test_an_area_is_a_share_of_the_frame(self) -> None:
        area = ScreenArea.of_pixels(480, 270, 960, 540, (1920, 1080))
        assert area == ScreenArea(0.25, 0.25, 0.5, 0.5)
        assert area.centre == (0.5, 0.5)

    def test_it_maps_back_onto_any_frame_size(self) -> None:
        assert ScreenArea(0.25, 0.25, 0.5, 0.5).pixels((1280, 720)) == (320, 180, 640, 360)

    @pytest.mark.parametrize(
        "x, y, w, h", [(-0.1, 0, 0.5, 0.5), (0.6, 0, 0.5, 0.5), (0, 0, 0, 0.5), (0, 0.8, 0.1, 0.3)]
    )
    def test_it_stays_inside_the_frame(self, x: float, y: float, w: float, h: float) -> None:
        with pytest.raises(DomainError):
            ScreenArea(x, y, w, h)

    def test_it_knows_what_it_holds(self) -> None:
        box = ScreenArea(0.0, 0.3, 0.2, 0.3)
        assert box.holds((0.1, 0.4)) and not box.holds((0.5, 0.4))


class TestWebcam:
    def test_the_face_is_inside_the_webcam(self) -> None:
        box = ScreenArea(0.0, 0.3, 0.2, 0.3)
        assert Webcam(box, ScreenArea(0.05, 0.35, 0.05, 0.08)).box == box
        with pytest.raises(DomainError):
            Webcam(box, ScreenArea(0.6, 0.35, 0.05, 0.08))


class TestSceneReport:
    def test_only_a_confident_no_counts_as_another_game(self) -> None:
        assert SceneReport("Tenebrae Lux", False, 0.95).shows_other_game
        assert not SceneReport("không rõ", False, MIN_GAME_CONFIDENCE - 0.1).shows_other_game
        assert not SceneReport("GTA 6", True, 0.9).shows_other_game

    def test_the_confidence_is_a_share(self) -> None:
        with pytest.raises(DomainError):
            SceneReport("GTA 6", True, 1.5)

    def test_the_action_on_screen_is_on_a_ten_point_scale(self) -> None:
        assert SceneReport("GTA 6", True, 0.9, "xe nổ", 9).action == 9
        with pytest.raises(DomainError):
            SceneReport("GTA 6", True, 0.9, "xe nổ", 11)
