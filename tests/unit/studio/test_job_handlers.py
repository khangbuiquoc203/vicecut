"""The real job handlers: input validation and delegation (scanner / rehook are fakes)."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest

from tests.fakes import FakeClock
from tests.unit.test_found_videos_app import VN, MemoryStore
from vicecut.application.use_cases.job_handlers import RehookClipJob, ScanVodJob
from vicecut.application.use_cases.jobs import CancelToken, JobCancelledError
from vicecut.domain.errors import DomainError, ExternalServiceError, LoginRequiredError
from vicecut.domain.found_videos import FoundStatus, FoundVideo
from vicecut.domain.hooks import HookCandidate, HookDecision, HookKind
from vicecut.domain.scanned_videos import ScannedVideo


@dataclass
class _ScanResult:
    candidates: int
    produced: tuple[object, ...]
    video_id: str = "abcdefghijk"
    title: str = "GTA 6 #1"


@dataclass
class FakeScanner:
    calls: list[tuple[str, int | None]] = field(default_factory=list)
    fails: bool = False
    sign_in: bool = False

    def scan(self, url: str, max_clips: int | None) -> _ScanResult:
        self.calls.append((url, max_clips))
        if self.sign_in:
            raise LoginRequiredError("YouTube asks for a signed-in session for this video")
        if self.fails:
            raise ExternalServiceError("HTTP 403")
        return _ScanResult(candidates=9, produced=(object(), object()))


@dataclass
class MemoryScanLog:
    scans: dict[str, ScannedVideo] = field(default_factory=dict)

    def find(self, video_id: str) -> ScannedVideo | None:
        return self.scans.get(video_id)

    def record(self, scan: ScannedVideo) -> None:
        self.scans[scan.video_id] = scan


def scan_job(
    scanner: FakeScanner, log: MemoryScanLog | None = None, found: MemoryStore | None = None
) -> ScanVodJob:
    return ScanVodJob(scanner, log or MemoryScanLog(), found or MemoryStore(), FakeClock(AT))  # type: ignore[arg-type]


@dataclass
class FakeRehook:
    calls: list[str] = field(default_factory=list)

    def rehook(self, moment_id: str) -> HookDecision:
        self.calls.append(moment_id)
        chosen = HookCandidate("Ủa xe tôi đâu", HookKind.CREATIVE)
        return HookDecision(chosen, (chosen,))


AT = datetime(2026, 11, 29, 14, 0, tzinfo=UTC)


def progress(steps: list[str]) -> Any:
    return lambda value, step: steps.append(f"{value:.2f} {step}")


URL = "https://www.youtube.com/watch?v=abcdefghijk"


def test_scan_validates_input_and_delegates() -> None:
    scanner, steps = FakeScanner(), []
    job = scan_job(scanner)
    assert job.run({"url": URL}, progress(steps), CancelToken()) == "2 clips from 9 moments"
    assert scanner.calls == [(URL, None)]  # no number: the scan aims for clips_per_hour
    other = "https://youtu.be/bcdefghijkl"
    job.run({"url": other, "max_clips": "5"}, progress([]), CancelToken())
    assert scanner.calls[-1] == (other, 5)
    for bad in (
        {"url": "https://evil.example/x"},
        {"url": "https://www.youtube.com/@AnhBaGaming"},
        {"url": "https://youtu.be/cdefghijklm", "max_clips": "x"},
        {"url": "https://youtu.be/cdefghijklm", "max_clips": "41"},
    ):
        with pytest.raises(DomainError):
            job.run(bad, progress([]), CancelToken())


def test_a_video_is_scanned_once() -> None:
    scanner, log = FakeScanner(), MemoryScanLog()
    job = scan_job(scanner, log)
    job.run({"url": URL}, progress([]), CancelToken())
    assert log.scans["abcdefghijk"] == ScannedVideo("abcdefghijk", "GTA 6 #1", 2, AT)
    again = job.run({"url": "https://youtu.be/abcdefghijk?t=5"}, progress([]), CancelToken())
    assert again.startswith("Already scanned on 2026-11-29") and len(scanner.calls) == 1


def test_scans_run_one_at_a_time_and_a_duplicate_waiting_its_turn_is_skipped() -> None:
    started, release = threading.Event(), threading.Event()

    class SlowScanner(FakeScanner):
        def scan(self, url: str, max_clips: int | None) -> _ScanResult:
            started.set()
            release.wait(5)
            return super().scan(url, max_clips)

    scanner, log = SlowScanner(), MemoryScanLog()
    job = scan_job(scanner, log)
    results: list[str] = []
    first = threading.Thread(target=lambda: job.run({"url": URL}, progress([]), CancelToken()))
    first.start()
    started.wait(5)
    second = threading.Thread(
        target=lambda: results.append(job.run({"url": URL}, progress([]), CancelToken()))
    )
    second.start()
    second.join(0.2)
    assert second.is_alive() and scanner.calls == []  # waits for the GPU
    release.set()
    first.join(5)
    second.join(5)
    assert results[0].startswith("Already scanned") and len(scanner.calls) == 1


def test_a_failed_scan_is_not_recorded_so_it_can_run_again() -> None:
    scanner, log = FakeScanner(fails=True), MemoryScanLog()
    with pytest.raises(ExternalServiceError):
        scan_job(scanner, log).run({"url": URL}, progress([]), CancelToken())
    assert log.scans == {}


def test_scan_respects_cancellation() -> None:
    token = CancelToken()
    token.cancel()
    with pytest.raises(JobCancelledError):
        scan_job(FakeScanner()).run({"url": "https://youtu.be/abcdefghijk"}, progress([]), token)


def test_rehook_needs_a_clip_and_returns_the_new_hook() -> None:
    rehook = FakeRehook()
    job = RehookClipJob(rehook)  # type: ignore[arg-type]  # duck-typed fake of RehookService
    assert job.run({"clip_id": "m1"}, progress([]), CancelToken()) == "Ủa xe tôi đâu"
    assert rehook.calls == ["m1"]
    with pytest.raises(DomainError):
        job.run({}, progress([]), CancelToken())


def test_a_sign_in_wall_sets_the_video_aside_so_it_is_not_scanned_again() -> None:
    found = MemoryStore()
    video = FoundVideo("abcdefghijk", "GTA 6", VN, 3600, 10, AT, True, AT).scanned(AT)
    found.save(video)
    job, log = scan_job(FakeScanner(sign_in=True), found=found), MemoryScanLog()
    with pytest.raises(LoginRequiredError):
        job.run({"url": "https://youtu.be/abcdefghijk"}, lambda p, s: None, CancelToken())
    assert found.get("abcdefghijk").status is FoundStatus.SIGN_IN_REQUIRED
    assert found.unfinished(datetime(2100, 1, 1, tzinfo=UTC)) == []  # never retried on its own
    assert log.scans == {}  # not recorded as scanned either
    assert found.get("abcdefghijk").restored().status is FoundStatus.NEW  # the user may retry


def test_a_sign_in_wall_on_a_link_discover_never_found_just_fails() -> None:
    with pytest.raises(LoginRequiredError):
        scan_job(FakeScanner(sign_in=True)).run(
            {"url": "https://youtu.be/zzzzzzzzzzz"}, lambda p, s: None, CancelToken()
        )
