"""How much a clip should catch someone scrolling fast: the AI judge's rating (it reads the speech
and the chat, it cannot see) and, when the picture was looked at, how much happens on screen.

A GTA clip lives on its picture (crashes, chases, explosions, a body flying), so the picture weighs
in; the judge still weighs more, since a loud reaction is what makes people stop.
"""

from __future__ import annotations

from vicecut.domain.errors import DomainError

ACTION_WEIGHT = 0.4  # share of the appeal that comes from the picture
_SCALE = range(11)


def clip_appeal(viral_score: int, action: int | None) -> float:
    """``action``: 0 (nothing moves) to 10 (wild chaos); ``None`` when the picture was not seen."""
    if viral_score not in _SCALE or (action is not None and action not in _SCALE):
        raise DomainError(f"score {viral_score} or action {action} is off the 0-10 scale")
    if action is None:
        return float(viral_score)
    return (1 - ACTION_WEIGHT) * viral_score + ACTION_WEIGHT * action
