"""After the queue posts, each clip follows its post: Published or Failed.

The queue (``PublishService``) only knows posts. Without this the clip would stay "Scheduled"
for good, whatever happened to its post. ``reconcile`` compares every finished post with its
clip, so posts made by any round (Studio's timer, the engine, ``vicecut publish``) and posts
made before this existed are all caught up.
"""

from __future__ import annotations

from vicecut.application.events import clip_status_changed, publication_status_changed
from vicecut.application.ports import ClipReviewStore, EventPublisher, PublicationStore
from vicecut.application.publish import PublishService
from vicecut.domain.clip_publishing import follow, path_to_failed, path_to_published
from vicecut.domain.errors import NotFoundError
from vicecut.domain.models import PublicationStatus

# A clip with posts that both failed and succeeded counts as published: it is on TikTok.
_OUTCOMES = (PublicationStatus.FAILED, PublicationStatus.PUBLISHED)


class ClipPublishingSync:
    def __init__(
        self, clips: ClipReviewStore, posts: PublicationStore, events: EventPublisher
    ) -> None:
        self._clips = clips
        self._posts = posts
        self._events = events
        self._settled: set[str] = set()  # published clips: a published post never changes

    def reconcile(self) -> int:
        """Moves every clip whose status lags behind its post; returns how many moved."""
        return sum(self._follow(moment_id, outcome) for moment_id, outcome in self._outcomes())

    def _outcomes(self) -> list[tuple[str, PublicationStatus]]:
        latest: dict[str, PublicationStatus] = {}
        for status in _OUTCOMES:
            for post in self._posts.publications_with_status(status):
                latest[post.moment_id] = status
        return [(m, s) for m, s in latest.items() if m not in self._settled]

    def _follow(self, moment_id: str, outcome: PublicationStatus) -> int:
        try:
            current = self._clips.reviewable(moment_id).status
        except NotFoundError:  # a post of a clip Studio does not list (removed, engine-only)
            return 0
        published = outcome is PublicationStatus.PUBLISHED
        path = path_to_published(current) if published else path_to_failed(current)
        status = follow(current, path)
        if published:
            self._settled.add(moment_id)
        if not path:
            return 0
        self._clips.set_status(moment_id, status)
        self._events.publish(clip_status_changed(moment_id, status.value))
        return 1


class PublishingRound:
    """One round: post what is due, announce each post, then let the clips follow."""

    def __init__(
        self, queue: PublishService, sync: ClipPublishingSync, events: EventPublisher
    ) -> None:
        self._queue = queue
        self._sync = sync
        self._events = events

    def __call__(self) -> int:
        """Returns how many posts were sent (published or failed)."""
        done = self._queue.publish_due()
        for post in done:
            self._events.publish(publication_status_changed(post.id, post.status.value))
        self._sync.reconcile()
        return len(done)
