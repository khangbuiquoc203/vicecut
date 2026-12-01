"""The streamer's face: the one that stays in the same place across the sampled frames.

A webcam does not move, while faces in the game come and go; a cut-scene close-up can be the largest
face in a frame (seen on a GTA VI video), so "the largest face" is the wrong rule.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from statistics import median

from vicecut.adapters.media.layouts import Rect

SAME_PLACE = 0.5  # centres closer than this share of the face's size: the same face


@dataclass(slots=True)
class _Track:
    rects: list[Rect]
    frames: set[int] = field(default_factory=set)

    def holds(self, rect: Rect) -> bool:
        first = self.rects[0]
        return (
            abs(rect.cx - first.cx) <= SAME_PLACE * first.w
            and abs(rect.cy - first.cy) <= SAME_PLACE * first.h
        )


def steady_face(per_frame: Sequence[Sequence[Rect]], min_presence: float = 0.3) -> Rect | None:
    """The face found in the most frames at the same place (the larger on a tie), when it is in
    at least ``min_presence`` of them."""
    tracks = _tracks(per_frame)
    if not tracks:
        return None
    best = max(tracks, key=lambda t: (len(t.frames), median(r.area for r in t.rects)))
    if len(best.frames) / len(per_frame) < min_presence:
        return None
    return Rect(
        int(median(r.x for r in best.rects)),
        int(median(r.y for r in best.rects)),
        int(median(r.w for r in best.rects)),
        int(median(r.h for r in best.rects)),
    )


def _tracks(per_frame: Sequence[Sequence[Rect]]) -> list[_Track]:
    tracks: list[_Track] = []
    for index, rects in enumerate(per_frame):
        for rect in rects:
            track = next((t for t in tracks if t.holds(rect)), None)
            if track is None:
                tracks.append(_Track([rect], {index}))
            else:
                track.rects.append(rect)
                track.frames.add(index)
    return tracks
