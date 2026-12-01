"""Recognising YouTube's "sign in" walls so the user gets an honest, actionable message.

ViceCut never bypasses them. If the user's own cookies are configured (opt-in, Settings > Live)
yt-dlp already sends them; without cookies the error says how to provide them.
"""

from __future__ import annotations

from vicecut.domain.errors import ExternalServiceError, LoginRequiredError

_MARKERS = (
    "sign in to confirm your age",
    "confirm your age",
    "age-restricted",
    "sign in to confirm you",
    "this video is private",
    "members-only",
)
HINT = (
    "YouTube asks for a signed-in session for this video (age restriction or a bot check). "
    "ViceCut does not work around that. If you want to use your own account, add your "
    "YouTube cookies in Settings > Live (they grant access to your session: use only your own)."
)


def needs_login(message: str) -> bool:
    lowered = message.lower()
    return any(marker in lowered for marker in _MARKERS)


def translated(exc: ExternalServiceError) -> ExternalServiceError:
    """``LoginRequiredError`` with the hint when the failure was a sign-in wall; else unchanged."""
    return LoginRequiredError(HINT) if needs_login(str(exc)) else exc
