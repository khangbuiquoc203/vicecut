"""One video is never scanned twice at once; a scan from a link marks the video in Discover."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

import pytest

from tests.fakes import FakeClock
from tests.unit.test_found_videos_app import VN, MemoryStore, NoActiveJobs, Submitted
from vicecut.application.job_requests import (
    FIND_VIDEOS,
    SCAN_VOD,
    JobRequestDeps,
    JobRequests,
    JobStarted,
    ScanRequest,
    video_key,
)
from vicecut.application.ports import JobRecord
from vicecut.domain.found_videos import FoundStatus, FoundVideo
from vicecut.domain.jobs import Job
from vicecut.domain.storage_policy import StorageFullError

NOW = datetime(2026, 12, 1, 10, tzinfo=UTC)
ID = "dQw4w9WgXcQ"


@dataclass
class Full:
    full: bool

    def ensure_room(self) -> None:
        if self.full:
            raise StorageFullError("storage limit reached")


class World:
    def __init__(self) -> None:
        self.jobs, self.active, self.store = Submitted(), NoActiveJobs(), MemoryStore()
        self.room = Full(False)
        deps = JobRequestDeps(self.jobs, self.active, self.store, FakeClock(NOW), self.room)
        self.requests = JobRequests(deps)

    def running(self, kind: str, params: dict[str, str]) -> None:
        """What the job repository says while the submitted job is queued or running."""
        job_id = f"job{len(self.jobs.jobs)}"
        self.active.records.append(JobRecord(Job(job_id, kind), params, NOW, NOW))


@pytest.fixture
def w() -> World:
    return World()


def test_the_same_video_twice_gives_back_the_running_scan(w: World) -> None:
    first = w.requests.scan(ScanRequest(f"https://www.youtube.com/watch?v={ID}"))
    w.running(SCAN_VOD, w.jobs.jobs[0][1])
    again = w.requests.scan(ScanRequest(f"https://youtu.be/{ID}", max_clips=3))  # other link form
    assert first == JobStarted("job1", existing=False)
    assert again == JobStarted("job1", existing=True)
    assert len(w.jobs.jobs) == 1


def test_another_video_or_a_finished_scan_starts_a_new_job(w: World) -> None:
    w.requests.scan(ScanRequest(f"https://www.youtube.com/watch?v={ID}"))
    w.running(SCAN_VOD, w.jobs.jobs[0][1])
    other = w.requests.scan(ScanRequest("https://www.youtube.com/watch?v=aaaaaaaaaaa"))
    assert other.existing is False
    w.active.records.clear()  # both finished
    assert w.requests.scan(ScanRequest(f"https://youtu.be/{ID}")).existing is False
    assert len(w.jobs.jobs) == 3


def test_a_scan_from_a_link_marks_the_video_scanned_in_discover(w: World) -> None:
    w.store.save(FoundVideo(ID, "GTA 6", VN, 3600, 10, NOW, True, NOW))
    w.requests.scan(ScanRequest(f"https://www.youtube.com/watch?v={ID}", title="GTA 6"))
    assert w.store.get(ID).status is FoundStatus.SCANNED
    url = f"https://www.youtube.com/watch?v={ID}"
    assert w.jobs.jobs == [(SCAN_VOD, {"url": url, "title": "GTA 6"})]


def test_a_search_while_one_runs_is_that_search(w: World) -> None:
    assert w.requests.search() == JobStarted("job1", existing=False)
    w.running(FIND_VIDEOS, {})
    assert w.requests.search() == JobStarted("job1", existing=True)
    assert w.jobs.jobs == [(FIND_VIDEOS, {})]


def test_links_match_by_video_id_and_other_links_as_written() -> None:
    assert video_key(f"https://m.youtube.com/watch?feature=x&v={ID}") == ID
    assert video_key("  not a link ") == "not a link"


def test_a_full_data_folder_holds_new_scans_back(w: World) -> None:
    w.room.full = True
    with pytest.raises(StorageFullError):
        w.requests.scan(ScanRequest(f"https://www.youtube.com/watch?v={ID}"))
    assert w.jobs.jobs == []
    assert w.requests.search().existing is False  # a search takes no room
