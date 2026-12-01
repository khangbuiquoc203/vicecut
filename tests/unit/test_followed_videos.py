"""The followed streamers' finished videos are found and scanned without asking (ADR 0011)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from datetime import timedelta

from tests.unit.test_found_videos_app import (
    NOW,
    VN,
    FakeSearch,
    Following,
    details,
    hit,
    world,
)
from tests.unit.test_vod_regions import Notes
from vicecut.adapters.youtube.video_search import YtDlpVideoSearch, channel_url
from vicecut.application.job_requests import SCAN_VOD
from vicecut.application.progress import use_progress
from vicecut.domain.found_videos import FoundStatus, FoundVideo, followed_picks
from vicecut.domain.models import Channel

ANH_BA = Channel("@AnhBaGaming", "@AnhBaGaming", "Anh Ba Gaming")


def found(video_id: str, hours_old: float, followed: bool) -> FoundVideo:
    published = NOW - timedelta(hours=hours_old)
    video = FoundVideo(video_id, "GTA 6 #1", VN, 3600, 10, published, True, NOW)
    return replace(video, from_followed=followed)


def test_a_followed_streamers_videos_are_found_and_marked() -> None:
    search = FakeSearch(
        of_channel={ANH_BA.channel_id: [hit("m1"), hit("pc", title="Build PC 2026")]},
        details_of={"m1": details()},
    )
    w = world(search, Following([ANH_BA, Channel("@gone", "@gone", "Gone")]))
    notes = Notes()
    with use_progress(notes):
        assert w.finder.find().new == 1
    assert w.store.videos["m1"].from_followed and w.store.videos["m1"].channel == ANH_BA
    assert search.checked == ["m1"]  # not GTA VI: no request
    assert any("@gone" in line and "failed" in line for line in notes.lines)


def test_without_scan_followed_the_channels_are_not_looked_at() -> None:
    search = FakeSearch(of_channel={ANH_BA.channel_id: [hit("m1")]}, details_of={"m1": details()})
    w = world(search, Following([ANH_BA]), scan_followed=False)
    with use_progress(Notes()):
        assert w.finder.find().new == 0


def test_the_followed_videos_are_scanned_first_and_newest_first() -> None:
    w = world(FakeSearch(), auto_scan=True, auto_scan_per_day=3)
    for video in (found("old", 30, True), found("new", 2, True), found("other", 1, False)):
        w.store.save(video)
    w.store.save(found("other2", 1, False))
    started = w.service.autopilot()
    assert len(started) == 3
    urls = [params["url"] for kind, params in w.jobs.jobs if kind == SCAN_VOD]
    assert [u.rsplit("=", 1)[1] for u in urls][:2] == ["new", "old"]
    assert all("max_clips" not in params for _, params in w.jobs.jobs)  # clips_per_hour decides


def test_followed_videos_are_scanned_even_with_the_autopilot_off() -> None:
    w = world(FakeSearch())
    w.store.save(found("f", 2, True))
    w.store.save(found("o", 2, False))
    assert w.service.autopilot() == ["job1"]
    assert w.store.get("f").status is FoundStatus.SCANNED
    assert w.store.get("o").status is FoundStatus.NEW


def test_followed_picks_keeps_the_followed_streamers_videos_not_dismissed() -> None:
    videos = [found("a", 1, True).dismissed(), found("b", 1, True), found("c", 1, False)]
    assert [v.video_id for v in followed_picks(videos)] == ["b"]


def test_a_followed_scan_that_never_finished_is_started_again_later() -> None:
    w = world(FakeSearch())
    w.store.save(found("cut", 30, True).scanned(NOW - timedelta(hours=7)))  # restart killed it
    w.store.save(found("done", 30, True).scanned(NOW - timedelta(hours=7)))
    w.store.finished.add("done")
    w.store.save(found("queued", 30, True).scanned(NOW - timedelta(hours=1)))  # may still run
    assert w.service.autopilot() == ["job1"]
    assert w.jobs.jobs[0][1]["url"].endswith("cut")


def test_ytdlp_reads_the_streams_tab_then_the_videos_tab() -> None:
    asked: list[str] = []

    def extract(url: str, options: Mapping[str, object]) -> Mapping[str, object]:
        asked.append(url)
        return {"entries": [{"id": url[-6:], "title": "GTA 6 #5", "duration": 9572}, "junk"]}

    hits = YtDlpVideoSearch(extract).channel_videos(ANH_BA, 4)  # type: ignore[arg-type]
    assert asked == [
        "https://www.youtube.com/@AnhBaGaming/streams",
        "https://www.youtube.com/@AnhBaGaming/videos",
    ]
    assert [h.channel for h in hits] == [ANH_BA, ANH_BA] and hits[0].duration_s == 9572
    uc = Channel("UCc_gMV4N9vJtpy7GcMUHaVw", "@tructiepgame-official", "Trực Tiếp Game")
    assert channel_url(uc) == "https://www.youtube.com/channel/UCc_gMV4N9vJtpy7GcMUHaVw"
