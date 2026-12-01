"""Demo GTA VI videos: a search that answers from a fixed list, and a few suggestions to start with.

Titles and channels are invented, so screenshots and E2E runs never show a real creator.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta

from vicecut.application.ports.videos import FoundVideoStore, VideoDetails
from vicecut.domain.errors import NotFoundError
from vicecut.domain.found_videos import FoundVideo, VideoHit
from vicecut.domain.models import Channel

_CHANNELS = (
    Channel("UCdemo01", "@vicecityvn", "Vice City Việt Nam"),
    Channel("UCdemo02", "@leonidagaming", "Leonida Gaming"),
    Channel("UCdemo03", "@anhemchoigame", "Anh Em Chơi Game"),
)
# (id, title, channel, minutes, views, hours ago, was live)
_VIDEOS = (
    ("demoGta6a01", "GTA 6 tập 1: lần đầu đặt chân tới Vice City", 0, 182, 412_000, 20, True),
    ("demoGta6b02", "Chơi GTA 6 cùng anh em: phi vụ cướp ngân hàng", 1, 47, 98_500, 30, False),
    ("demoGta6c03", "GTA 6 trực tiếp: 10 tiếng khám phá Leonida", 2, 604, 233_000, 52, True),
    ("demoGta6d04", "GTA 6 tập 2: Lucia và Jason bị truy nã", 0, 156, 151_000, 70, True),
    ("demoGta6e05", "Thử lái mọi siêu xe trong GTA 6", 1, 28, 64_200, 96, False),
)
_SEEDED = 3  # the first ones are already on the Discover page; the search finds the rest


class DemoVideoSearch:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def search(self, query: str, limit: int) -> Sequence[VideoHit]:
        return [_hit(row) for row in _VIDEOS][:limit]

    def channel_videos(self, channel: Channel, limit: int) -> Sequence[VideoHit]:
        return []  # the demo's followed streamers have nothing new: no scan starts by itself

    def details(self, video_id: str) -> VideoDetails:
        for row in _VIDEOS:
            if row[0] == video_id:
                hit = _hit(row)
                published = self._now - timedelta(hours=row[5])
                return VideoDetails(hit.title, hit.duration_s, hit.views, published, row[6])
        raise NotFoundError(f"no demo video {video_id}")


def seed_found_videos(store: FoundVideoStore, now: datetime) -> None:
    search = DemoVideoSearch(now)
    for row in _VIDEOS[:_SEEDED]:
        details = search.details(row[0])
        hit = _hit(row)
        store.save(
            FoundVideo(
                hit.video_id,
                hit.title,
                hit.channel,
                hit.duration_s,
                hit.views,
                details.published_at,
                details.was_live,
                now,
            )
        )


def _hit(row: tuple[str, str, int, int, int, int, bool]) -> VideoHit:
    video_id, title, channel, minutes, views, _hours, _live = row
    return VideoHit(video_id, title, _CHANNELS[channel], minutes * 60.0, views)
