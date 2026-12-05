"""``WebcamFinder``: the streamer's webcam, from frames of every clip footage of one video.

The webcam is the lasting box of edges that holds the face seen at the same place in most frames
(``webcam_overlay``). Frames from moments minutes apart tell a webcam from a game face; one short
clip of a still cut-scene can look like an overlay everywhere, so a box also needs the rest of the
frame to change. Without a box there is no webcam: the clip gets the blurred-background layout,
the safe choice (a game character stacked as the streamer is worse than no webcam).
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

from vicecut.adapters.media.faces import YuNetFaces
from vicecut.adapters.media.layouts import Rect
from vicecut.adapters.media.steady_face import steady_face
from vicecut.adapters.media.webcam_overlay import (
    MAX_OUTSIDE_SHARE,
    outside_share,
    overlay_box,
    persistent_edges,
)
from vicecut.domain.screen import ScreenArea, Webcam

WIDTH = 640  # frames are compared at this width
FRAMES = 9  # in all, spread over the footage files
MAX_FILES = 6
MIN_FRAMES = 6
FACE_PRESENCE = 0.5  # the streamer's face is in at least this share of the frames


class OverlayWebcamFinder:
    def __init__(self, faces: YuNetFaces | None = None) -> None:
        self._faces = faces or YuNetFaces()

    def find(self, footage: Sequence[Path]) -> Webcam | None:
        import cv2

        frames = list(_frames(cv2, footage[:MAX_FILES]))
        if len(frames) < MIN_FRAMES:
            return None
        face = steady_face([self._faces.faces(f) for f in frames], FACE_PRESENCE)
        if face is None:
            return None
        lasting = persistent_edges([_edges(cv2, f) for f in frames])
        box = overlay_box(lasting, face)
        if box is None or outside_share(lasting, box) > MAX_OUTSIDE_SHARE:
            return None
        size = (lasting.shape[1], lasting.shape[0])
        return Webcam(_area(box, size), _area(face, size))


def _frames(cv2: Any, files: Sequence[Path]) -> Iterator[Any]:
    """``FRAMES`` frames spread over the files (at least three each), resized to ``WIDTH``."""
    per_file = max(3, math.ceil(FRAMES / max(1, len(files))))
    for path in files:
        capture = cv2.VideoCapture(str(path))
        try:
            total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
            for index in range(per_file):
                capture.set(cv2.CAP_PROP_POS_FRAMES, (index + 1) * total // (per_file + 1))
                ok, frame = capture.read()
                if ok:
                    height, width = frame.shape[:2]
                    yield cv2.resize(frame, (WIDTH, round(height * WIDTH / width)))
        finally:
            capture.release()


def _edges(cv2: Any, frame: Any) -> Any:
    """Edges widened by a pixel, so a border that shifts by one pixel still counts as lasting."""
    import numpy as np

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return cv2.dilate(cv2.Canny(gray, 60, 150), np.ones((3, 3), np.uint8)) > 0


def _area(rect: Rect, size: tuple[int, int]) -> ScreenArea:
    width, height = size
    x, y = max(0, rect.x), max(0, rect.y)
    w, h = min(rect.w, width - x), min(rect.h, height - y)
    return ScreenArea.of_pixels(x, y, w, h, size)
