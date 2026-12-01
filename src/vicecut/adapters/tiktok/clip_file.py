"""Every publisher checks the clip file first: a clip deleted by retention (or by hand) fails
that one post with a clear reason instead of crashing the whole publishing round."""

from __future__ import annotations

from pathlib import Path

from vicecut.domain.errors import PublishError


def require_clip_file(video: Path) -> None:
    if not video.is_file():
        raise PublishError(f"the clip file is missing: {video}")
