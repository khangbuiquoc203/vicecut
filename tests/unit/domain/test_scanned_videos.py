"""A video is scanned once: its id is read from the link, and a finished scan is recorded."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from vicecut.domain.errors import DomainError
from vicecut.domain.scanned_videos import ScannedVideo, youtube_video_id

AT = datetime(2026, 11, 29, 14, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=pqUB-DF_9yA",
        "https://www.youtube.com/watch?feature=share&v=pqUB-DF_9yA&t=60",
        "https://youtube.com/live/pqUB-DF_9yA?si=x",
        "https://youtu.be/pqUB-DF_9yA?t=10",
        "https://www.youtube.com/shorts/pqUB-DF_9yA",
    ],
)
def test_the_video_id_is_read_from_any_youtube_link(url: str) -> None:
    assert youtube_video_id(url) == "pqUB-DF_9yA"


@pytest.mark.parametrize(
    "url", ["https://www.youtube.com/@AnhBaGaming", "https://youtu.be/", "https://x.com/v=1"]
)
def test_a_link_without_a_video_is_refused(url: str) -> None:
    with pytest.raises(DomainError):
        youtube_video_id(url)


def test_a_scan_record_needs_an_id_and_a_clip_count() -> None:
    assert ScannedVideo("pqUB-DF_9yA", "GTA 6 #2", 5, AT).clips == 5
    with pytest.raises(DomainError):
        ScannedVideo("", "GTA 6 #2", 5, AT)
    with pytest.raises(DomainError):
        ScannedVideo("pqUB-DF_9yA", "GTA 6 #2", -1, AT)
