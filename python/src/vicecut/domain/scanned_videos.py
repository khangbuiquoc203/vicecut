"""Every past video is scanned once: a finished scan is recorded, and a link to a video that was
scanned before is skipped (manual or automatic). A scan that failed is not recorded, so the video
can be scanned again."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

from vicecut.domain.errors import DomainError

# watch?v=ID (anywhere in the query), youtu.be/ID, /live/ID, /shorts/ID: YouTube ids are 11 chars.
_VIDEO_ID = re.compile(
    r"^https://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?(?:.*&)?v=|live/|shorts/)|youtu\.be/)"
    r"([\w-]{11})(?![\w-])"
)


def youtube_video_id(url: str) -> str:
    match = _VIDEO_ID.match(url.strip())
    if match is None:
        raise DomainError(f"not a link to a YouTube video: {url[:100]!r}")
    return match.group(1)


@dataclass(frozen=True, slots=True)
class ScannedVideo:
    video_id: str
    title: str
    clips: int  # clips the scan made (0 is a finished scan too: nothing stood out)
    scanned_at: datetime

    def __post_init__(self) -> None:
        if not self.video_id or self.clips < 0:
            raise DomainError(f"invalid scan record {self.video_id!r} ({self.clips} clips)")
