"""Posting from Studio: the round posts, the clip follows its post, failed posts can be retried."""

from __future__ import annotations

import threading
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from tests.fakes import FakeClock, FakeNotifier, FakePublisher, InMemoryStore, SequentialIds
from tests.unit.studio.test_clip_copy import FakeReviewStore
from tests.unit.test_use_cases import publish_service
from vicecut.adapters.events.in_memory_bus import InMemoryEventBus
from vicecut.adapters.tiktok.dry_run import DryRunPublisher
from vicecut.application.publication_sync import ClipPublishingSync, PublishingRound
from vicecut.application.publish import PublishService, PublishSettings
from vicecut.application.publish_router import UniformPublishers
from vicecut.application.use_cases.clips import ClipReviewDeps, ClipReviewService
from vicecut.application.use_cases.publications import PublicationActions, PublicationDeps
from vicecut.bootstrap.periodic import PeriodicTask
from vicecut.domain.cadence import CadencePolicy
from vicecut.domain.clips import ClipStatus
from vicecut.domain.errors import (
    ConfigError,
    InvalidTransitionError,
    NotFoundError,
    PublishError,
)
from vicecut.domain.models import PublicationStatus
from vicecut.domain.post_text import CaptionConfig


@dataclass
class World:
    clips: FakeReviewStore
    posts: InMemoryStore
    tiktok: FakePublisher
    bus: InMemoryEventBus
    queue: PublishService
    review: ClipReviewService
    round: PublishingRound
    actions: PublicationActions

    def post_id(self) -> str:
        return next(iter(self.posts.publications))

    def clip(self) -> ClipStatus:
        return self.clips.clips["m1"].status

    def events(self) -> list[str]:
        return [e.event.name for e in self.bus.since(0)]


@pytest.fixture
def world() -> World:
    clips, posts, bus = FakeReviewStore(), InMemoryStore(), InMemoryEventBus()
    tiktok = FakePublisher()
    queue = publish_service(posts, tiktok, FakeClock())
    review = ClipReviewService(ClipReviewDeps(clips, queue, bus))
    sync = ClipPublishingSync(clips, posts, bus)
    actions = PublicationActions(PublicationDeps(queue, clips, bus))
    clips.add(ClipStatus.RENDERED)
    round_ = PublishingRound(queue, sync, bus)
    return World(clips, posts, tiktok, bus, queue, review, round_, actions)


class TestTheClipFollowsItsPost:
    def test_a_published_post_makes_the_clip_published(self, world: World) -> None:
        world.review.approve("m1")
        assert world.clip() is ClipStatus.SCHEDULED
        assert world.round() == 1
        assert world.clip() is ClipStatus.PUBLISHED
        assert world.events()[-2:] == ["publication.status_changed", "clip.status_changed"]

    def test_a_failed_post_makes_the_clip_failed(self, world: World) -> None:
        world.review.approve("m1")
        world.tiktok.fail = True
        world.round()
        assert world.clip() is ClipStatus.FAILED
        assert world.posts.publications[world.post_id()].error == "upload failed"

    def test_posts_finished_before_the_sync_existed_are_caught_up(self, world: World) -> None:
        world.review.approve("m1")
        post = world.posts.publications[world.post_id()]
        world.posts.update_publication(replace(post, status=PublicationStatus.PUBLISHED))
        sync = ClipPublishingSync(world.clips, world.posts, world.bus)
        assert sync.reconcile() == 1 and world.clip() is ClipStatus.PUBLISHED
        assert sync.reconcile() == 0  # settled: not looked at again

    def test_a_post_of_a_clip_studio_does_not_list_is_skipped(self, world: World) -> None:
        world.review.approve("m1")
        del world.clips.clips["m1"]
        assert world.round() == 1  # posted, nothing to move, no crash


class TestRetryAndRelease:
    def test_retry_queues_the_post_again_and_the_clip_is_scheduled(self, world: World) -> None:
        world.review.approve("m1")
        world.tiktok.fail = True
        world.round()
        world.tiktok.fail = False
        post = world.actions.retry(world.post_id())
        assert post.status is PublicationStatus.QUEUED and post.error is None
        assert world.clip() is ClipStatus.SCHEDULED
        world.round()
        assert world.clip() is ClipStatus.PUBLISHED and len(world.tiktok.posts) == 1

    def test_only_a_failed_post_can_be_retried(self, world: World) -> None:
        world.review.approve("m1")
        with pytest.raises(InvalidTransitionError):
            world.actions.retry(world.post_id())
        with pytest.raises(NotFoundError):
            world.actions.retry("nope")

    def test_release_lets_a_held_post_into_the_queue(self, world: World) -> None:
        world.review.approve("m1")
        post = world.posts.publications[world.post_id()]
        world.posts.update_publication(replace(post, status=PublicationStatus.HELD))
        assert world.actions.release(post.id).status is PublicationStatus.QUEUED
        assert world.events()[-1] == "publication.status_changed"
        with pytest.raises(InvalidTransitionError):
            world.actions.release(post.id)


class _GatedPublisher(FakePublisher):
    """Holds the first post open until a second round has had its chance to overlap."""

    def __init__(self) -> None:
        super().__init__()
        self.second_round: threading.Thread | None = None

    def publish(self, account: str, video: Path, caption: str) -> str:
        if self.second_round is not None and not self.second_round.is_alive():
            self.second_round.start()
            self.second_round.join(timeout=0.05)  # without the lock it would post now
        return super().publish(account, video, caption)


def test_two_rounds_at_once_send_a_post_only_once(world: World) -> None:
    tiktok = _GatedPublisher()
    queue = publish_service(world.posts, tiktok, FakeClock())
    ClipReviewService(ClipReviewDeps(world.clips, queue, world.bus)).approve("m1")
    tiktok.second_round = threading.Thread(target=queue.publish_due)
    queue.publish_due()
    tiktok.second_round.join()
    assert len(tiktok.posts) == 1


class TestPeriodicTask:
    def test_a_failing_round_is_logged_and_the_timer_goes_on(self) -> None:
        calls: list[int] = []

        def bad_round() -> None:
            calls.append(1)
            raise ConfigError("no account")

        timer = PeriodicTask("publisher", bad_round, lambda: 60, 5)
        timer.tick()
        timer.tick()
        assert calls == [1, 1]

    def test_a_crashing_round_does_not_escape(self) -> None:
        def crash() -> None:
            raise RuntimeError("boom")

        PeriodicTask("publisher", crash, lambda: 60, 5).tick()


def test_a_missing_clip_file_fails_that_post_only(tmp_path: Path) -> None:
    with pytest.raises(PublishError, match="clip file is missing"):
        DryRunPublisher(tmp_path).publish("main", tmp_path / "gone.mp4", "caption")


def test_a_paused_queue_posts_nothing_until_resumed(world: World) -> None:
    paused = {"on": True}
    settings = lambda: PublishSettings(  # noqa: E731
        ("a1",), CaptionConfig(), CadencePolicy(max_per_day=6), paused=paused["on"]
    )
    queue = PublishService(
        UniformPublishers(world.tiktok), world.posts, settings, FakeClock(), SequentialIds("p"),
        FakeNotifier(),
    )  # fmt: skip
    ClipReviewService(ClipReviewDeps(world.clips, queue, world.bus)).approve("m1")
    assert queue.publish_due() == [] and world.tiktok.posts == []
    assert world.posts.publications_with_status(PublicationStatus.QUEUED)  # still waiting
    paused["on"] = False
    assert [p.status for p in queue.publish_due()] == [PublicationStatus.PUBLISHED]
