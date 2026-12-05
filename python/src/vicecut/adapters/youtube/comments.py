"""Top comments of a video through yt-dlp (no replies), for the timestamps viewers mention."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from vicecut.adapters.deps import require
from vicecut.adapters.youtube.login import translated
from vicecut.application.ports.moments import CommentBatch
from vicecut.domain.comment_signals import CommentText
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import LiveStream


class YtDlpComments:
    def __init__(self, extra: Callable[[], Mapping[str, Any]] = dict) -> None:
        self._extra = extra  # the user's cookies, when they set them

    def fetch(self, stream: LiveStream, limit: int) -> CommentBatch:
        yt_dlp = require("yt_dlp", "yt-dlp")
        # max comments, max parents, max replies, max replies per thread; top comments first
        youtube = {"max_comments": [str(limit), str(limit), "0", "0"], "comment_sort": ["top"]}
        options = {
            **self._extra(),
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noprogress": True,
            "getcomments": True,
            "extractor_args": {"youtube": youtube},
        }
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(stream.url, download=False) or {}
        except yt_dlp.utils.DownloadError as exc:
            raise translated(ExternalServiceError(str(exc))) from exc
        return batch_from_info(info)


def batch_from_info(info: Mapping[str, Any]) -> CommentBatch:
    raw = info.get("comments") or []
    comments = tuple(
        CommentText(str(c.get("text") or ""), int(c.get("like_count") or 0))
        for c in raw
        if isinstance(c, Mapping)
    )
    return CommentBatch(comments, disabled=not comments and info.get("comment_count") is None)
