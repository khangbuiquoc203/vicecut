"""Finding GTA VI videos: search, check, store; scan and dismiss; the autopilot and its timer."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.fakes import FakeClock
from tests.unit.studio.test_api import wait_for_job
from tests.unit.test_vod_regions import Notes
from vicecut.adapters.storage.sqlite.connection import Database
from vicecut.adapters.storage.sqlite.found_video_store import SqliteFoundVideoStore
from vicecut.adapters.youtube.video_search import THIS_WEEK_NEWEST, YtDlpVideoSearch, published
from vicecut.application.job_requests import (
    FIND_VIDEOS,
    SCAN_VOD,
    JobRequestDeps,
    JobRequests,
    JobStarted,
)
from vicecut.application.ports import JobRecord
from vicecut.application.ports.videos import VideoDetails
from vicecut.application.progress import use_progress
from vicecut.application.use_cases.jobs import CancelToken
from vicecut.application.videos import (
    FindVideosJob,
    FoundVideoService,
    VideoFinder,
    VideoSources,
)
from vicecut.bootstrap.factories.demo import DemoStudioAdapters
from vicecut.bootstrap.studio import Studio, build_studio
from vicecut.bootstrap.studio_videos import LateJobs, SearchTimer
from vicecut.domain.app_settings import AppSettings
from vicecut.domain.errors import (
    ConfigError,
    ExternalServiceError,
    LoginRequiredError,
    NotFoundError,
)
from vicecut.domain.found_videos import FoundStatus, FoundVideo, VideoHit
from vicecut.domain.models import Channel
from vicecut.domain.settings_videos import VideoSearchSettings
from vicecut.domain.storage_policy import StorageFullError

NOW = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
VN = Channel("UC1", "@kenh", "Kênh Game Việt", auto_discovered=True)


@dataclass
class Settings:
    videos: VideoSearchSettings = field(default_factory=VideoSearchSettings)

    def current(self) -> AppSettings:
        return replace(AppSettings(), videos=self.videos)


@dataclass
class FakeSearch:
    hits: dict[str, list[VideoHit]] = field(default_factory=dict)
    details_of: dict[str, VideoDetails] = field(default_factory=dict)
    broken_queries: set[str] = field(default_factory=set)
    checked: list[str] = field(default_factory=list)
    of_channel: dict[str, list[VideoHit]] = field(default_factory=dict)  # by channel id

    def channel_videos(self, channel: Channel, limit: int) -> Sequence[VideoHit]:
        if channel.channel_id not in self.of_channel:
            raise ExternalServiceError("HTTP 404")
        return self.of_channel[channel.channel_id][:limit]

    def search(self, query: str, limit: int) -> Sequence[VideoHit]:
        if query in self.broken_queries:
            raise ExternalServiceError("HTTP 429")
        return self.hits.get(query, [])[:limit]

    def details(self, video_id: str) -> VideoDetails:
        self.checked.append(video_id)
        if video_id not in self.details_of:
            raise LoginRequiredError("sign in")
        return self.details_of[video_id]


@dataclass
class MemoryStore:
    videos: dict[str, FoundVideo] = field(default_factory=dict)
    scanned_ids: set[str] = field(default_factory=set)  # have moments from an earlier scan
    finished: set[str] = field(default_factory=set)  # recorded in the scan log

    def unfinished(self, before: datetime) -> Sequence[FoundVideo]:
        return [
            v
            for v in self.videos.values()
            if v.status is FoundStatus.SCANNED
            and v.scanned_at is not None
            and v.scanned_at < before
            and v.video_id not in self.finished
        ]

    def save(self, video: FoundVideo) -> None:
        self.videos[video.video_id] = video

    def get(self, video_id: str) -> FoundVideo:
        if video_id not in self.videos:
            raise NotFoundError(video_id)
        return self.videos[video_id]

    def list(self, status: FoundStatus) -> Sequence[FoundVideo]:
        return [v for v in self.videos.values() if v.status is status]

    def known(self, video_id: str) -> bool:
        return video_id in self.videos or video_id in self.scanned_ids


@dataclass
class Submitted:
    jobs: list[tuple[str, dict[str, str]]] = field(default_factory=list)

    def submit(self, kind: str, params: Mapping[str, str]) -> str:
        self.jobs.append((kind, dict(params)))
        return f"job{len(self.jobs)}"


@dataclass
class NoActiveJobs:
    records: list[JobRecord] = field(default_factory=list)

    def unfinished(self) -> Sequence[JobRecord]:
        return self.records


def requests(jobs: Submitted, store: MemoryStore, clock: FakeClock) -> JobRequests:
    return JobRequests(JobRequestDeps(jobs, NoActiveJobs(), store, clock))


def hit(video_id: str, title: str = "GTA 6 tập 1 cùng anh em", minutes: float = 60) -> VideoHit:
    return VideoHit(video_id, title, VN, minutes * 60, 1000)


def details(hours_old: float = 5, minutes: float = 60, views: int = 5000) -> VideoDetails:
    return VideoDetails(
        "GTA 6 tập 1 cùng anh em", minutes * 60, views, NOW - timedelta(hours=hours_old), True
    )


@dataclass
class Following:
    channels: list[Channel] = field(default_factory=list)

    def followed(self) -> Sequence[Channel]:
        return self.channels

    def blocked_ids(self) -> frozenset[str]:
        return frozenset()


@dataclass
class World:
    search: FakeSearch
    store: MemoryStore
    jobs: Submitted
    settings: Settings
    finder: VideoFinder
    service: FoundVideoService


def world(search: FakeSearch, following: Following | None = None, **videos: object) -> World:
    store, jobs = MemoryStore(), Submitted()
    settings = Settings(replace(VideoSearchSettings(), queries=("q1", "q2"), **videos))  # type: ignore[arg-type]
    clock = FakeClock(NOW)
    sources = VideoSources(search, following or Following())
    return World(
        search, store, jobs, settings,
        VideoFinder(sources, store, settings, clock),
        FoundVideoService(store, requests(jobs, store, clock), settings, clock),
    )  # fmt: skip


class TestFinder:
    def test_new_matching_videos_are_stored_once(self) -> None:
        search = FakeSearch(
            hits={
                "q1": [hit("a"), hit("b", title="GTA 5 RP"), hit("short", minutes=2)],
                "q2": [hit("a"), hit("old"), hit("live"), hit("walled")],
            },
            details_of={
                "a": details(),
                "old": details(hours_old=24 * 30),
                "live": replace(details(), live_now=True),
            },
        )
        w, notes = world(search), Notes()
        with use_progress(notes):
            result = w.finder.find()
        assert (result.looked_at, result.new) == (6, 1)
        assert list(w.store.videos) == ["a"] and w.store.videos["a"].was_live
        assert search.checked == ["a", "old", "live", "walled"]  # GTA 5 and the Short: no request
        assert "1 new GTA VI video(s)" in notes.lines

    def test_known_or_already_scanned_videos_are_not_checked_again(self) -> None:
        search = FakeSearch(hits={"q1": [hit("seen"), hit("scanned")]}, details_of={})
        w = world(search)
        w.store.save(FoundVideo("seen", "GTA 6", VN, 3600, 1, NOW, True, NOW))
        w.store.scanned_ids.add("scanned")
        with use_progress(Notes()):
            assert w.finder.find().new == 0
        assert search.checked == []

    def test_a_failing_query_does_not_stop_the_others(self) -> None:
        search = FakeSearch(
            hits={"q2": [hit("a")]}, details_of={"a": details()}, broken_queries={"q1"}
        )
        w, notes = world(search), Notes()
        with use_progress(notes):
            assert w.finder.find().new == 1
        assert any("“q1” failed" in line for line in notes.lines)


class TestService:
    def seeded(self, **videos: object) -> World:
        w = world(FakeSearch(), **videos)
        for video_id, views in (("hot", 50_000), ("warm", 5_000), ("cold", 50)):
            w.store.save(
                FoundVideo(video_id, "GTA 6", VN, 3600, views, NOW - timedelta(hours=10), True, NOW)
            )
        return w

    def test_scan_starts_the_scan_job_and_the_video_is_not_suggested_again(self) -> None:
        w = self.seeded()
        assert w.service.scan("hot") == JobStarted("job1", existing=False)
        url = "https://www.youtube.com/watch?v=hot"
        assert w.jobs.jobs == [(SCAN_VOD, {"url": url, "title": "GTA 6"})]
        assert w.store.get("hot").status is FoundStatus.SCANNED
        assert [v.video_id for v in w.service.new_videos()] == ["warm", "cold"]
        w.service.scan("warm", max_clips=5)
        assert w.jobs.jobs[-1][1]["max_clips"] == "5"

    def test_dismiss_hides_a_video_and_unknown_ids_are_404(self) -> None:
        w = self.seeded()
        w.service.dismiss("cold")
        assert w.store.get("cold").status is FoundStatus.DISMISSED
        with pytest.raises(NotFoundError):
            w.service.scan("nope")

    def test_the_autopilot_is_off_by_default(self) -> None:
        assert self.seeded().service.autopilot() == []

    def test_the_autopilot_scans_the_hottest_within_the_daily_budget(self) -> None:
        w = self.seeded(auto_scan=True, auto_scan_per_day=2)
        w.store.save(
            replace(
                w.store.get("cold"), status=FoundStatus.SCANNED, scanned_at=NOW - timedelta(hours=1)
            )
        )
        started = w.service.autopilot()
        assert started == ["job1"]  # one scan today already, budget 2
        assert w.jobs.jobs[0][1]["url"].endswith("hot")
        assert w.service.autopilot() == []  # budget used up

    def test_the_search_job_finds_then_runs_the_autopilot(self) -> None:
        search = FakeSearch(hits={"q1": [hit("a")]}, details_of={"a": details()})
        w = world(search, auto_scan=True)
        with use_progress(Notes()):
            result = FindVideosJob(w.finder, w.service).run({}, lambda p, s: None, CancelToken())
        assert result == "1 new videos (1 scans started)"
        assert w.jobs.jobs[0][0] == SCAN_VOD


class TestTimer:
    def test_searches_a_minute_after_start_then_every_interval(self) -> None:
        clock, jobs, settings = FakeClock(NOW), Submitted(), Settings()
        timer = SearchTimer(requests(jobs, MemoryStore(), clock), settings, clock)
        assert timer.tick() is False
        clock.advance(seconds=61)
        assert timer.tick() is True and jobs.jobs == [(FIND_VIDEOS, {})]
        clock.advance(minutes=60)
        assert timer.tick() is False
        clock.advance(minutes=121)
        assert timer.tick() is True

    def test_nothing_happens_while_the_search_is_off(self) -> None:
        clock, jobs = FakeClock(NOW), Submitted()
        off = Settings(replace(VideoSearchSettings(), enabled=False))
        timer = SearchTimer(requests(jobs, MemoryStore(), clock), off, clock)
        clock.advance(days=1)
        assert timer.tick() is False and jobs.jobs == []
        timer.stop()

    def test_late_jobs_need_a_runner(self) -> None:
        with pytest.raises(ConfigError):
            LateJobs().submit(FIND_VIDEOS, {})


class TestSqliteStore:
    @pytest.fixture
    def store(self, tmp_path: Path) -> SqliteFoundVideoStore:
        db = Database(tmp_path / "db.sqlite", FakeClock())
        db.migrate()
        return SqliteFoundVideoStore(db)

    def test_round_trip_listing_and_known(self, store: SqliteFoundVideoStore) -> None:
        older = FoundVideo("v1", "GTA 6 tập 1", VN, 3600, 10, NOW - timedelta(days=2), True, NOW)
        newer = FoundVideo("v2", "GTA 6 tập 2", VN, 1800, 20, NOW - timedelta(days=1), False, NOW)
        store.save(older)
        store.save(newer)
        assert [v.video_id for v in store.list(FoundStatus.NEW)] == ["v2", "v1"]
        assert store.get("v1") == older
        store.save(older.scanned(NOW))
        assert (
            store.get("v1").scanned_at == NOW
            and store.list(FoundStatus.SCANNED)[0].video_id == "v1"
        )
        assert store.known("v2") and not store.known("v3")
        assert [v.video_id for v in store.unfinished(NOW + timedelta(hours=1))] == ["v1"]
        assert store.unfinished(NOW) == []  # started too recently
        with pytest.raises(NotFoundError):
            store.get("v3")


class TestYtDlpSearch:
    def test_search_results_become_hits(self) -> None:
        asked: list[tuple[str, object]] = []

        def extract(url: str, options: Mapping[str, object]) -> Mapping[str, object]:
            asked.append((url, options))
            return {"entries": [
                {"id": "a", "title": "GTA 6 tập 1", "channel": "Kênh", "channel_id": "UC1",
                 "uploader_id": "@kenh", "duration": 3600, "view_count": 12},
                {"title": "no id"}, "junk",
            ]}  # fmt: skip

        hits = YtDlpVideoSearch(extract).search("gta 6", 10)  # type: ignore[arg-type]
        assert [(h.video_id, h.channel.handle, h.duration_s) for h in hits] == [
            ("a", "@kenh", 3600.0)
        ]
        assert THIS_WEEK_NEWEST in asked[0][0] and asked[0][1] == {
            "extract_flat": "in_playlist",
            "playlistend": 10,
        }

    def test_details_say_when_and_whether_it_was_live(self) -> None:
        def extract(url: str, options: Mapping[str, object]) -> Mapping[str, object]:
            return {"title": "T", "duration": 7200, "view_count": 5, "live_status": "was_live",
                    "release_timestamp": 1_764_000_000}  # fmt: skip

        found = YtDlpVideoSearch(extract).details("a")  # type: ignore[arg-type]
        assert found.was_live and not found.live_now and found.published_at.year == 2025

    def test_sign_in_walls_and_missing_dates(self) -> None:
        def walled(url: str, options: Mapping[str, object]) -> Mapping[str, object]:
            raise ExternalServiceError("Sign in to confirm your age")

        with pytest.raises(LoginRequiredError):
            YtDlpVideoSearch(walled).details("a")  # type: ignore[arg-type]
        assert published({"upload_date": "20261120"}).day == 20
        with pytest.raises(ExternalServiceError):
            published({"id": "x"})


@pytest.fixture
def demo(tmp_path: Path) -> Iterator[Studio]:
    built = build_studio(DemoStudioAdapters(tmp_path, step_s=0.0), demo=True, spa_dir=tmp_path)
    yield built
    built.shutdown()


def test_the_api_lists_searches_scans_and_dismisses(demo: Studio) -> None:
    api = TestClient(demo.app)
    found = api.get("/api/v1/videos/found").json()
    assert len(found) == 3 and found[0]["title"].startswith("GTA 6")
    search = api.post("/api/v1/videos:search")
    assert search.status_code == 202
    assert wait_for_job(api, search.json()["job_id"])["status"] == "succeeded"
    ids = [v["video_id"] for v in api.get("/api/v1/videos/found").json()]
    assert len(ids) == 5
    scan = api.post(f"/api/v1/videos/found/{ids[0]}:scan", json={"max_clips": 2})
    assert scan.status_code == 202 and scan.json()["job_id"]
    assert api.post(f"/api/v1/videos/found/{ids[1]}:dismiss").status_code == 204
    assert len(api.get("/api/v1/videos/found").json()) == 3
    assert api.post("/api/v1/videos/found/nope:dismiss").status_code == 404


def test_the_autopilot_stops_when_the_data_folder_is_full() -> None:
    class Full:
        def ensure_room(self) -> None:
            raise StorageFullError("storage limit reached")

    store, jobs, clock = MemoryStore(), Submitted(), FakeClock(NOW)
    settings = Settings(replace(VideoSearchSettings(), auto_scan=True, auto_scan_per_day=3))
    store.save(FoundVideo("hot", "GTA 6", VN, 3600, 50_000, NOW - timedelta(hours=10), True, NOW))
    full = JobRequests(JobRequestDeps(jobs, NoActiveJobs(), store, clock, Full()))
    assert FoundVideoService(store, full, settings, clock).autopilot() == []
    assert jobs.jobs == [] and store.get("hot").status is FoundStatus.NEW
