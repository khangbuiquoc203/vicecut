"""The webcam overlay is the lasting box of edges around the streamer's face."""

from __future__ import annotations

import numpy as np
import pytest

from vicecut.adapters.media.layouts import Rect
from vicecut.adapters.media.webcam_overlay import (
    BoolImage,
    outside_share,
    overlay_box,
    persistent_edges,
)

H, W = 360, 640
FACE = Rect(40, 160, 50, 60)  # inside the webcam at the left
CAM = Rect(10, 130, 120, 120)


def outline(image: BoolImage, box: Rect) -> BoolImage:
    image[box.y, box.x : box.x + box.w] = True
    image[box.y + box.h - 1, box.x : box.x + box.w] = True
    image[box.y : box.y + box.h, box.x] = True
    image[box.y : box.y + box.h, box.x + box.w - 1] = True
    return image


def frame_edges(seed: int, cam: bool = True) -> BoolImage:
    """Random game edges that change every frame, plus the webcam's border when there is one."""
    rng = np.random.default_rng(seed)
    image = rng.random((H, W)) > 0.9
    return outline(image, CAM) if cam else image


class TestPersistentEdges:
    def test_only_the_edges_in_almost_every_frame_last(self) -> None:
        lasting = persistent_edges([frame_edges(i) for i in range(10)])
        assert lasting[CAM.y, CAM.x + 5] and lasting.sum() < 2 * (CAM.w + CAM.h) * 2

    def test_a_webcam_hidden_in_some_frames_does_not_last(self) -> None:
        frames = [frame_edges(i, cam=i % 2 == 0) for i in range(10)]
        assert not persistent_edges(frames)[CAM.y, CAM.x + 5]

    def test_no_frames_is_an_error(self) -> None:
        with pytest.raises(ValueError):
            persistent_edges([])


class TestOverlayBox:
    def test_the_box_around_the_face_is_the_webcam(self) -> None:
        lasting = outline(np.zeros((H, W), bool), CAM)
        assert overlay_box(lasting, FACE) == CAM

    def test_a_box_elsewhere_is_not_the_webcam(self) -> None:
        lasting = outline(np.zeros((H, W), bool), Rect(400, 20, 200, 100))  # chat panel
        assert overlay_box(lasting, FACE) is None

    def test_the_outline_of_the_face_itself_is_not_a_box(self) -> None:
        lasting = outline(np.zeros((H, W), bool), Rect(42, 162, 46, 56))
        assert overlay_box(lasting, FACE) is None

    def test_a_scattered_blob_around_the_face_is_not_a_box(self) -> None:
        lasting = np.zeros((H, W), bool)
        lasting[CAM.y : CAM.y + CAM.h, CAM.x + 60] = True  # one line through the face
        lasting[CAM.y + 60, CAM.x : CAM.x + CAM.w] = True
        assert overlay_box(lasting, FACE) is None

    def test_the_whole_frame_is_not_a_webcam(self) -> None:
        lasting = outline(np.zeros((H, W), bool), Rect(0, 0, W, H))
        assert overlay_box(lasting, FACE) is None


def test_a_still_scene_has_lasting_edges_outside_the_box() -> None:
    still = frame_edges(1)  # the same frame over and over: every edge lasts
    assert outside_share(still, CAM) > 0.05
    assert outside_share(outline(np.zeros((H, W), bool), CAM), CAM) == 0.0
