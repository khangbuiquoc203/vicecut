"""Use case: the user acts on a post in the Publishing queue.

Retry sends a failed post again (its clip goes from Failed back to Scheduled); release lets a
held post (from a channel ViceCut found itself) into the queue.
"""

from __future__ import annotations

from dataclasses import dataclass

from vicecut.application.events import clip_status_changed, publication_status_changed
from vicecut.application.ports import ClipReviewStore, EventPublisher
from vicecut.application.publish import PublishService
from vicecut.domain.clip_publishing import follow
from vicecut.domain.clips import ClipCommand, ClipStatus
from vicecut.domain.errors import NotFoundError
from vicecut.domain.models import Publication


@dataclass(frozen=True, slots=True)
class PublicationDeps:
    queue: PublishService
    clips: ClipReviewStore
    events: EventPublisher


class PublicationActions:
    def __init__(self, deps: PublicationDeps) -> None:
        self._deps = deps

    def retry(self, publication_id: str) -> Publication:
        post = self._announce(self._deps.queue.retry(publication_id))
        self._clip_back_to_queue(post.moment_id)
        return post

    def release(self, publication_id: str) -> Publication:
        return self._announce(self._deps.queue.approve(publication_id))

    def _announce(self, post: Publication) -> Publication:
        self._deps.events.publish(publication_status_changed(post.id, post.status.value))
        return post

    def _clip_back_to_queue(self, moment_id: str) -> None:
        try:
            current = self._deps.clips.reviewable(moment_id).status
        except NotFoundError:
            return
        if current is not ClipStatus.FAILED:
            return
        status = follow(current, (ClipCommand.RETRY,))
        self._deps.clips.set_status(moment_id, status)
        self._deps.events.publish(clip_status_changed(moment_id, status.value))
