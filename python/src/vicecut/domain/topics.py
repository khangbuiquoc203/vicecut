"""ViceCut's subject is GTA 6, and its audience is Vietnamese streamers and YouTubers."""

from __future__ import annotations

import re

# "gta 6", "gta6", "gta vi", "gtavi", "grand theft auto 6/vi". "gta v" and "gta 5" do not match.
_GTA6 = re.compile(
    r"gta\s*[-_]?\s*(?:6|vi)\b|gta6\b|gtavi\b|grand\s+theft\s+auto\s+(?:6|vi)\b",
    re.IGNORECASE,
)

DEFAULT_DISCOVERY_QUERIES = (
    "gta 6 live việt nam",
    "livestream gta 6 việt",
    "chơi gta 6 trực tiếp",
    "gta vi stream việt nam",
)
# Searches for videos (finished live streams and uploads), sorted by upload date (ADR 0008).
DEFAULT_VIDEO_QUERIES = (
    "gta 6 việt nam",
    "chơi gta 6",
    "gta 6 tập",
    "gta 6 trực tiếp",
    "gta vi việt nam",
)
DEFAULT_BASE_HASHTAGS = ("#gta6", "#gtavi", "#xuhuong", "#fyp")
DEFAULT_GAME_VOCABULARY = ("GTA 6", "GTA VI", "Vice City", "Jason", "Lucia", "Leonida", "anh em")
DEFAULT_CREDIT = "🎮 GTA 6 · {streamer}"


def mentions_gta6(text: str) -> bool:
    """True when a title or channel name is about GTA 6, not another game."""
    return _GTA6.search(text) is not None
