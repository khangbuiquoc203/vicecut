"""Finding the webcam overlay from frames taken at moments far apart in one video.

A webcam is pasted on top of the game at a fixed place: its border stays put while the game under
it changes, the way a TV channel's logo does. So the edges found in (almost) every frame are the
overlays', and the webcam is the overlay box with the streamer's face inside it. A face from the
game (a cut-scene close-up) is not in the same place minutes later and has no lasting box around
it. Measured on four GTA VI videos (2026-11-28): the framed and the rounded webcams were found, the
video without a webcam gave no box.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from vicecut.adapters.media.layouts import Rect

BoolImage = NDArray[np.bool_]

PERSISTENT_SHARE = 0.8  # an edge in this share of the frames belongs to an overlay
MAX_BOX_SHARE = 0.3  # a webcam covers at most this share of the frame
MIN_BOX_TO_FACE = 2.0  # the box is larger than the face it holds (else it is the face itself)
MIN_BORDER_COVER = 0.5  # share of the box outline that is a lasting edge
MAX_OUTSIDE_SHARE = 0.03  # lasting edges outside the box: a still scene, not an overlay
_BAND = 2  # pixels of slack when an edge is looked for on the box outline


def persistent_edges(edges: Sequence[BoolImage]) -> BoolImage:
    """The pixels that are an edge in at least ``PERSISTENT_SHARE`` of the frames."""
    if not edges:
        raise ValueError("no frames to compare")
    share: NDArray[np.float64] = np.mean(np.stack(edges), axis=0)
    return share >= PERSISTENT_SHARE


def overlay_box(persistent: BoolImage, face: Rect) -> Rect | None:
    """The box of lasting edges around the face, or ``None`` when there is none."""
    import cv2

    count, _, stats, _ = cv2.connectedComponentsWithStats(
        persistent.astype(np.uint8), connectivity=8
    )
    height, width = persistent.shape
    best: Rect | None = None
    for label in range(1, count):
        x, y, w, h = (int(v) for v in stats[label][:4])
        box = Rect(x, y, w, h)
        if _fits(box, face, width * height) and _outlined(persistent, box):
            best = box if best is None or box.area > best.area else best
    return best


def outside_share(persistent: BoolImage, box: Rect) -> float:
    """The share of the frame outside ``box`` that has lasting edges."""
    outside = persistent.copy()
    outside[box.y : box.y + box.h, box.x : box.x + box.w] = False
    free = persistent.size - box.area
    return float(outside.sum()) / free if free > 0 else 1.0


def _fits(box: Rect, face: Rect, frame_area: int) -> bool:
    holds = box.x <= face.cx <= box.x + box.w and box.y <= face.cy <= box.y + box.h
    return holds and MIN_BOX_TO_FACE * face.area <= box.area <= MAX_BOX_SHARE * frame_area


def _outlined(persistent: BoolImage, box: Rect) -> bool:
    """Most of the box's four sides lie on lasting edges."""
    sides = (
        persistent[box.y : box.y + _BAND + 1, box.x : box.x + box.w].any(axis=0),
        persistent[box.y + box.h - _BAND - 1 : box.y + box.h, box.x : box.x + box.w].any(axis=0),
        persistent[box.y : box.y + box.h, box.x : box.x + _BAND + 1].any(axis=1),
        persistent[box.y : box.y + box.h, box.x + box.w - _BAND - 1 : box.x + box.w].any(axis=1),
    )
    covered = sum(int(side.sum()) for side in sides)
    return covered / (2 * (box.w + box.h)) >= MIN_BORDER_COVER
