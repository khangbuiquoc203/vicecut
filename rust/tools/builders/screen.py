"""Fixtures for `domain/screen.py` and `domain/signals.py`: screen areas in pixels and back
(``round`` is half to even), the checks and their messages (dataclass ``repr`` with float
``repr``), and when a scene report counts."""

from __future__ import annotations

import struct
from collections.abc import Callable

from vicecut.domain.errors import DomainError
from vicecut.domain.screen import SceneReport, ScreenArea, Webcam
from vicecut.domain.signals import SignalPeak, SourceName, SourceSignal, clamp01

AREAS = [
    (0.0, 0.0, 1.0, 1.0), (0.1, 0.2, 0.3, 0.4), (0.7, 0.7, 0.3, 0.3), (0.5, 0.5, 0.5000005, 0.5),
    (0.5, 0.5, 0.500002, 0.5), (0.0, 0.0, 0.0, 0.5), (-0.1, 0.0, 0.5, 0.5), (0.0, 0.0, 0.5, -1.0),
    (0.25, 0.125, 0.0625, 0.03125), (1 / 3, 1 / 3, 1 / 3, 1 / 3), (0.9, 0.0, 0.2, 0.1),
]  # fmt: skip
FRAMES = [(1920, 1080), (1280, 720), (640, 360), (853, 480), (1, 1), (3, 5)]
PIXELS = [(0, 0, 1920, 1080), (1500, 760, 380, 300), (1, 1, 1, 1), (100, 50, 853, 430)]
POINTS = [(0.5, 0.5), (0.1, 0.2), (0.4, 0.6), (0.4000001, 0.6), (0.0, 0.0), (1.0, 1.0)]
SCENES = [
    ("GTA VI", True, 0.9, None), ("Minecraft", False, 0.6, 3), ("Minecraft", False, 0.59, 3),
    ("?", False, 0.0, 0), ("x", True, 1.0, 10), ("x", True, 1.5, None), ("x", True, -0.1, None),
    ("x", True, 0.5, 11), ("x", True, 0.5, -1),
]  # fmt: skip
WEBCAMS = [
    ((0.7, 0.7, 0.3, 0.3), (0.75, 0.75, 0.1, 0.1)),
    ((0.7, 0.7, 0.3, 0.3), (0.1, 0.1, 0.1, 0.1)),
    ((0.5, 0.5, 0.2, 0.2), (0.6, 0.6, 0.2, 0.2)),
]
PEAKS = [(0.0, 0.0), (12.5, 1.0), (3.0, 0.5), (-0.5, 0.5), (1.0, 1.0000001), (1.0, -0.0)]
CONFIDENCES = [0.0, 0.5, 1.0, 1.01, -0.01]
CLAMPS = [-1.0, -0.0, 0.0, 0.3, 1.0, 1.7, float("inf"), float("-inf")]


def _bits(x: float) -> str:
    """Infinities have no JSON form: floats that may be infinite go as their bit pattern."""
    return struct.pack(">d", x).hex()


def _answer(call: Callable[[], object]) -> dict[str, object]:
    try:
        return {"ok": call()}
    except DomainError as error:
        return {"error": str(error)}


def _area(x: float, y: float, w: float, h: float) -> object:
    area = ScreenArea(x, y, w, h)
    return {
        "centre": list(area.centre),
        "pixels": [list(area.pixels(f)) for f in FRAMES],
        "holds": [area.holds(p) for p in POINTS],
    }


def _of_pixels(pixels: tuple[int, int, int, int], frame: tuple[int, int]) -> object:
    area = ScreenArea.of_pixels(*pixels, frame)
    return [area.x, area.y, area.w, area.h]


def _webcam(box: tuple[float, ...], face: tuple[float, ...]) -> None:
    Webcam(ScreenArea(*box), ScreenArea(*face))


def _shows_other_game(game: str, target: bool, confidence: float, action: int | None) -> bool:
    return SceneReport(game, target, confidence, "", action).shows_other_game


def _peak(center_s: float, strength: float) -> None:
    SignalPeak(center_s, strength)


def _available(confidence: float) -> bool:
    return SourceSignal(SourceName.CHAT, (SignalPeak(1.0, 0.5),), confidence).available


def screen() -> dict[str, object]:
    return {
        "frames": [list(f) for f in FRAMES],
        "points": [list(p) for p in POINTS],
        "areas": [{"area": list(a), **_answer(lambda a=a: _area(*a))} for a in AREAS],
        "of_pixels": [
            {"pixels": list(p), "frame": list(f), **_answer(lambda p=p, f=f: _of_pixels(p, f))}
            for p in PIXELS
            for f in FRAMES[:2]
        ],
        "webcams": [
            {"box": list(b), "face": list(f), **_answer(lambda b=b, f=f: _webcam(b, f))}
            for b, f in WEBCAMS
        ],
        "scenes": [
            {"game": g, "target": t, "confidence": c, "action": a}
            | _answer(lambda g=g, t=t, c=c, a=a: _shows_other_game(g, t, c, a))
            for g, t, c, a in SCENES
        ],
        "peaks": [
            {"center_s": c, "strength": s, **_answer(lambda c=c, s=s: _peak(c, s))}
            for c, s in PEAKS
        ],
        "signals": [{"confidence": c, **_answer(lambda c=c: _available(c))} for c in CONFIDENCES],
        "clamp01": [{"value": _bits(v), "ok": _bits(clamp01(v))} for v in CLAMPS],
    }
