"""Posting wired into Studio: approved clips are posted while Studio runs, engine or not.

Before, only the engine (the live recorder) ran the publishing loop, so someone who only scans
videos approved clips that were never posted. The engine keeps its own loop for ``vicecut run``;
``PublishService.publish_due`` holds a lock, so the two never send the same post twice.
"""

from __future__ import annotations

from dataclasses import dataclass

from vicecut.application.publication_sync import ClipPublishingSync, PublishingRound
from vicecut.application.use_cases.publications import PublicationActions, PublicationDeps
from vicecut.bootstrap.factories import StudioAdapters
from vicecut.bootstrap.periodic import PeriodicTask

FIRST_ROUND_AFTER_S = 5.0  # soon after start: clips whose post finished while Studio was off


@dataclass(frozen=True, slots=True)
class PublishingParts:
    actions: PublicationActions
    timer: PeriodicTask


def build_publishing_parts(adapters: StudioAdapters) -> PublishingParts:
    queue, clips, events = adapters.publish_service, adapters.review_store, adapters.events
    sync = ClipPublishingSync(clips, adapters.publication_store, events)
    settings = adapters.settings_holder
    timer = PeriodicTask(
        "publisher",
        PublishingRound(queue, sync, events),
        lambda: settings.current().publishing.publish_interval_s,
        FIRST_ROUND_AFTER_S,
    )
    return PublishingParts(PublicationActions(PublicationDeps(queue, clips, events)), timer)
