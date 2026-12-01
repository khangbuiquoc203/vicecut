"""Noticing that yt-dlp could not solve YouTube's JavaScript ("n") challenge.

When it cannot, YouTube hands out download links that are throttled to a crawl, which looks like a
slow network. The usual cause is an outdated yt-dlp or a missing/old deno. We only report it.
"""

from __future__ import annotations

import logging

from vicecut.application.progress import current_progress

log = logging.getLogger(__name__)
_MARKERS = ("n challenge solving failed", "error solving n challenge")
HINT = (
    "yt-dlp could not solve YouTube's JavaScript challenge, so YouTube may slow the downloads "
    "down. Update yt-dlp (pip install -U yt-dlp) and make sure deno is installed."
)
_reported = False


class ChallengeWatch:
    """A yt-dlp ``logger`` that keeps quiet but remembers a failed challenge."""

    def __init__(self) -> None:
        self.failed = False

    def debug(self, message: str) -> None:
        pass

    def info(self, message: str) -> None:
        pass

    def warning(self, message: str) -> None:
        if any(marker in message.lower() for marker in _MARKERS):
            self.failed = True

    def error(self, message: str) -> None:
        log.debug("yt-dlp: %s", message)

    def report(self) -> None:
        """Tell the job log (and, once per run, the application log) if the challenge failed."""
        global _reported  # noqa: PLW0603 - once per process is the point
        if not self.failed:
            return
        current_progress().note(HINT)
        if not _reported:
            _reported = True
            log.warning(HINT)
