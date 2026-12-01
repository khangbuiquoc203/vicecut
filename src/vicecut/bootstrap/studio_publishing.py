"""Posting wired into Studio: approved clips are posted while Studio runs, engine or not.

Before, only the engine (the live recorder) ran the publishing loop, so someone who only scans
videos approved clips that were never posted. The engine keeps its own loop for ``vicecut run``;
``PublishService.publish_due`` holds a lock, so the two never send the same post twice.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass

from vicecut.application.publication_sync import ClipPublishingSync, PublishingRound
from vicecut.application.use_cases.publications import PublicationActions, PublicationDeps
from vicecut.bootstrap.factories import StudioAdapters
from vicecut.domain.errors import ViceCutError

log = logging.getLogger(__name__)
FIRST_ROUND_AFTER_S = 5.0  # soon after start: clips whose post finished while Studio was off


class PublishTimer:
    """Runs a publishing round every ``publishing.publish_interval_s`` (read every time, so a
    settings change applies without a restart)."""

    def __init__(self, round_: Callable[[], object], interval_s: Callable[[], float]) -> None:
        self._round = round_
        self._interval_s = interval_s
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="publisher", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def tick(self) -> None:
        """One round; a failure is logged, the timer keeps going."""
        try:
            self._round()
        except ViceCutError as exc:
            log.warning("publishing round: %s", exc)
        except Exception:  # last-resort guard: the timer must outlive one bad round
            log.exception("publishing round crashed")

    def _run(self) -> None:
        wait = FIRST_ROUND_AFTER_S
        while not self._stop.wait(wait):
            self.tick()
            wait = max(float(self._interval_s()), 1.0)


@dataclass(frozen=True, slots=True)
class PublishingParts:
    actions: PublicationActions
    timer: PublishTimer


def build_publishing_parts(adapters: StudioAdapters) -> PublishingParts:
    queue, clips, events = adapters.publish_service, adapters.review_store, adapters.events
    sync = ClipPublishingSync(clips, adapters.publication_store, events)
    settings = adapters.settings_holder
    timer = PublishTimer(
        PublishingRound(queue, sync, events),
        lambda: settings.current().publishing.publish_interval_s,
    )
    return PublishingParts(PublicationActions(PublicationDeps(queue, clips, events)), timer)
