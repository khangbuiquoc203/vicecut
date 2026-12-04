"""The demo with a stopped clock and counting IDs, so every start answers the same way.

``vicecut serve --demo --replayable`` runs it: the Rust port records the API against it and replays
the recording against the Rust binary, which needs the same IDs in the URLs and the same times in
the answers.
"""

from __future__ import annotations

from datetime import UTC, datetime
from functools import cached_property
from pathlib import Path

from vicecut.adapters.system import CountingIds, FixedClock
from vicecut.bootstrap.factories.demo import DemoStudioAdapters

DEMO_INSTANT = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


class ReplayableDemoAdapters(DemoStudioAdapters):
    def __init__(self, data_dir: Path | None = None) -> None:
        super().__init__(data_dir, step_s=0.0)

    @cached_property
    def clock(self) -> FixedClock:
        return FixedClock(DEMO_INSTANT)

    @cached_property
    def ids(self) -> CountingIds:
        return CountingIds()
