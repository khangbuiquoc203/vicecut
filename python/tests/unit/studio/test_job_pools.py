"""Long scans never make the other jobs wait."""

from __future__ import annotations

import threading

from vicecut.application.use_cases.job_pools import InlineJobs, JobPools


def test_inline_jobs_have_finished_when_submit_returns() -> None:
    jobs, ran = InlineJobs(), []
    jobs.submit("scan_vod", lambda: ran.append("scan"))
    jobs.submit("find_videos", lambda: ran.append("search"))
    assert ran == ["scan", "search"]
    jobs.shutdown()


def test_a_search_runs_at_once_while_every_scan_worker_is_busy() -> None:
    pools = JobPools(workers=1)
    scan_may_end, searched = threading.Event(), threading.Event()
    pools.submit("scan_vod", lambda: scan_may_end.wait(5))  # the only scan worker, busy
    pools.submit("find_videos", searched.set)
    try:
        assert searched.wait(2)  # one shared worker: it would wait for the scan to end
    finally:
        scan_may_end.set()
        pools.shutdown()


def test_scans_wait_for_a_scan_worker() -> None:
    pools = JobPools(workers=1)
    order: list[str] = []
    first_may_end, second_done = threading.Event(), threading.Event()

    def first() -> None:
        first_may_end.wait(5)
        order.append("first")

    def second() -> None:
        order.append("second")
        second_done.set()

    pools.submit("scan_vod", first)
    pools.submit("scan_vod", second)
    first_may_end.set()
    assert second_done.wait(2)
    pools.shutdown()
    assert order == ["first", "second"]
