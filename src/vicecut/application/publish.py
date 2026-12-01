"""Use case: queue produced clips for TikTok accounts and publish them under cadence limits."""

from __future__ import annotations

import logging
import threading
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path

from vicecut.application.ports import (
    Clock,
    IdFactory,
    Notifier,
    PublicationStore,
    Publisher,
)
from vicecut.domain.cadence import CadencePolicy
from vicecut.domain.errors import (
    DomainError,
    ExternalServiceError,
    InvalidTransitionError,
    NotFoundError,
)
from vicecut.domain.models import LiveStream, ProducedClip, Publication, PublicationStatus, Verdict
from vicecut.domain.post_text import CaptionConfig, build_caption

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PublishSettings:
    accounts: tuple[str, ...]
    caption: CaptionConfig
    cadence: CadencePolicy
    hold_auto_discovered: bool = True
    paused: bool = False  # the user paused posting: rounds post nothing, the queue keeps growing


@dataclass(frozen=True, slots=True)
class ApprovedClip:
    """What a publication needs to know about a clip."""

    moment_id: str
    path: Path
    verdict: Verdict
    stream: LiveStream


class PublishService:
    """Assigns clips to accounts (least-recently-used first) and posts when cadence allows."""

    def __init__(
        self,
        publishers: Mapping[str, Publisher],
        store: PublicationStore,
        settings: Callable[[], PublishSettings],
        clock: Clock,
        ids: IdFactory,
        notifier: Notifier,
    ) -> None:
        self._publishers = publishers
        self._store = store
        self._settings = settings  # read on every enqueue/publish: changes apply at once
        self._clock = clock
        self._ids = ids
        self._notifier = notifier
        self._posting = threading.Lock()  # Studio's timer and the engine may both run a round

    def enqueue(self, produced: ProducedClip) -> Publication:
        stream = produced.candidate.stream
        held = self._settings().hold_auto_discovered and stream.channel.auto_discovered
        status = PublicationStatus.HELD if held else PublicationStatus.QUEUED
        clip = ApprovedClip(produced.clip.moment_id, produced.clip.path, produced.verdict, stream)
        return self._add(clip, status)

    def enqueue_approved(self, clip: ApprovedClip) -> Publication:
        """A clip the user approved in Studio: it goes straight to the queue (never held)."""
        return self._add(clip, PublicationStatus.QUEUED)

    def _add(self, clip: ApprovedClip, status: PublicationStatus) -> Publication:
        publication = Publication(
            id=self._ids.new_id(),
            moment_id=clip.moment_id,
            account=self._pick_account(),
            clip_path=clip.path,
            caption=self.caption_for(clip),
            status=status,
            created_at=self._clock.now(),
        )
        self._store.add_publication(publication)
        return publication

    def caption_for(self, clip: ApprovedClip) -> str:
        """Exactly what a post of this clip says now: its copy in the caption template, with the
        base hashtags added (shown before approving, so the reviewer sees the real post)."""
        return build_caption(clip.verdict, clip.stream, self._settings().caption)

    def recaption(self, clip: ApprovedClip) -> None:
        """The user edited the clip's copy: rebuild the caption of its posts not yet published."""
        caption = self.caption_for(clip)
        for status in (PublicationStatus.QUEUED, PublicationStatus.HELD):
            for publication in self._store.publications_with_status(status):
                if publication.moment_id == clip.moment_id:
                    self._store.update_publication(replace(publication, caption=caption))

    def approve(self, publication_id: str) -> Publication:
        """A held post (from a channel ViceCut found itself) is released to the queue."""
        return self._move(publication_id, PublicationStatus.HELD)

    def retry(self, publication_id: str) -> Publication:
        """A failed post goes back to the queue; its error is cleared."""
        return self._move(publication_id, PublicationStatus.FAILED)

    def _move(self, publication_id: str, expected: PublicationStatus) -> Publication:
        publication = self._store.get_publication(publication_id)
        if publication is None:
            raise NotFoundError(f"no publication with id {publication_id}")
        if publication.status is not expected:
            raise InvalidTransitionError(f"publication {publication_id} is not {expected}")
        queued = replace(publication, status=PublicationStatus.QUEUED, error=None)
        self._store.update_publication(queued)
        return queued

    def publish_due(self) -> list[Publication]:
        """Publish every queued clip whose account is allowed to post now (one round at a time,
        so a post is never sent twice)."""
        with self._posting:
            if self._settings().paused:
                return []
            return self._publish_ready()

    def _publish_ready(self) -> list[Publication]:
        done: list[Publication] = []
        for publication in self._store.publications_with_status(PublicationStatus.QUEUED):
            if self._account_ready(publication.account):
                done.append(self._publish_one(publication))
        return done

    def _publish_one(self, publication: Publication) -> Publication:
        publisher = self._publishers[publication.account]
        try:
            ref = publisher.publish(publication.account, publication.clip_path, publication.caption)
        except ExternalServiceError as exc:
            failed = replace(publication, status=PublicationStatus.FAILED, error=str(exc)[:500])
            self._store.update_publication(failed)
            self._notifier.notify(f"❌ Đăng thất bại ({publication.account}): {exc}")
            return failed
        published = replace(
            publication,
            status=PublicationStatus.PUBLISHED,
            published_at=self._clock.now(),
            remote_ref=ref,
        )
        self._store.update_publication(published)
        self._notifier.notify(f"✅ Đã đăng lên {publication.account}: {ref}")
        return published

    def _account_ready(self, account: str) -> bool:
        now = self._clock.now()
        history = self._store.published_times(account, since=now - timedelta(days=1))
        return self._settings().cadence.can_post(history, now)

    def _pick_account(self) -> str:
        """Least loaded account: posts in the last 24 h plus clips already waiting for it."""
        accounts = self._settings().accounts
        if not accounts:
            raise DomainError("add a TikTok account on the Accounts page before publishing")
        since = self._clock.now() - timedelta(days=1)
        waiting = Counter(
            p.account for p in self._store.publications_with_status(PublicationStatus.QUEUED)
        )
        return min(accounts, key=lambda a: self._load(a, since, waiting[a]))

    def _load(self, account: str, since: datetime, waiting: int) -> tuple[int, datetime]:
        times: Sequence[datetime] = self._store.published_times(account, since)
        oldest = datetime.min.replace(tzinfo=since.tzinfo)
        return (len(times) + waiting, max(times, default=oldest))
