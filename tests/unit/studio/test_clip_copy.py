"""Editing a clip's caption/hashtags : rules, normalisation, queued posts."""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import pytest

from tests.fakes import FakeClock, FakePublisher, InMemoryStore
from tests.unit.test_use_cases import publish_service
from vicecut.adapters.events.in_memory_bus import InMemoryEventBus
from vicecut.application.ports import ReviewableClip
from vicecut.application.use_cases.clips import ClipCopyEdit, ClipReviewDeps, ClipReviewService
from vicecut.domain.clips import ClipCopy, ClipStatus, ClipTransitionError
from vicecut.domain.errors import DomainError, NotFoundError
from vicecut.domain.models import PublicationStatus, Verdict

VERDICT = Verdict(8, "Pha cứu thua", "Caption cũ", ("#gaming",), "funny", "chat bùng nổ")


@dataclass
class FakeReviewStore:
    clips: dict[str, ReviewableClip] = field(default_factory=dict)
    copies: list[tuple[str, ClipCopy]] = field(default_factory=list)

    def add(self, status: ClipStatus, moment_id: str = "m1") -> None:
        self.clips[moment_id] = ReviewableClip(
            moment_id, status, "clip.mp4", VERDICT, "vid1", "Độ Test"
        )

    def reviewable(self, moment_id: str) -> ReviewableClip:
        if moment_id not in self.clips:
            raise NotFoundError(moment_id)
        return self.clips[moment_id]

    def set_status(self, moment_id: str, status: ClipStatus) -> None:
        self.clips[moment_id] = replace(self.clips[moment_id], status=status)

    def save_copy(self, moment_id: str, copy: ClipCopy) -> None:
        self.copies.append((moment_id, copy))
        verdict = replace(self.clips[moment_id].verdict, caption=copy.caption)
        self.clips[moment_id] = replace(
            self.clips[moment_id], verdict=replace(verdict, hashtags=copy.hashtags)
        )


@dataclass
class World:
    store: FakeReviewStore
    posts: InMemoryStore
    bus: InMemoryEventBus
    service: ClipReviewService


@pytest.fixture
def world() -> World:
    store, posts, bus = FakeReviewStore(), InMemoryStore(), InMemoryEventBus()
    publisher = publish_service(posts, FakePublisher(), FakeClock())
    return World(store, posts, bus, ClipReviewService(ClipReviewDeps(store, publisher, bus)))


def test_edit_normalises_hashtags_and_announces_the_change(world: World) -> None:
    world.store.add(ClipStatus.RENDERED)
    edit = ClipCopyEdit("  Không ai ngờ luôn  ", ("gaming", "#Gaming", " #vn ", "bad tag!"))
    world.service.edit_copy("m1", edit)
    assert world.store.copies == [("m1", ClipCopy("Không ai ngờ luôn", ("#gaming", "#vn")))]
    assert world.store.clips["m1"].status is ClipStatus.RENDERED
    assert [e.event.name for e in world.bus.since(0)] == ["clip.status_changed"]


def test_edit_rewrites_the_caption_of_waiting_posts_only(world: World) -> None:
    world.store.add(ClipStatus.RENDERED)
    world.service.approve("m1")
    published = replace(
        next(iter(world.posts.publications.values())), id="old", status=PublicationStatus.PUBLISHED
    )
    world.posts.add_publication(published)
    world.service.edit_copy("m1", ClipCopyEdit("Caption mới", ("#vn",)))
    waiting = world.posts.publications_with_status(PublicationStatus.QUEUED)
    assert len(waiting) == 1 and "Caption mới" in waiting[0].caption and "#vn" in waiting[0].caption
    assert world.posts.publications["old"].caption == published.caption


def test_published_or_invalid_copy_is_rejected(world: World) -> None:
    world.store.add(ClipStatus.PUBLISHED)
    with pytest.raises(ClipTransitionError):
        world.service.edit_copy("m1", ClipCopyEdit("x", ()))
    world.store.add(ClipStatus.RENDERED, "m2")
    with pytest.raises(DomainError):
        world.service.edit_copy("m2", ClipCopyEdit("x" * 2201, ()))
    with pytest.raises(NotFoundError):
        world.service.edit_copy("nope", ClipCopyEdit("x", ()))
    assert world.store.copies == []


def test_a_rejection_can_be_undone(world: World) -> None:
    world.store.add(ClipStatus.RENDERED)
    assert world.service.reject("m1") is ClipStatus.REJECTED
    assert world.service.reopen("m1") is ClipStatus.PENDING_REVIEW
    assert world.service.approve("m1") is ClipStatus.SCHEDULED
    with pytest.raises(ClipTransitionError):
        world.service.reopen("m1")  # only a rejected clip goes back to review


def test_the_preview_is_exactly_the_caption_the_post_gets(world: World) -> None:
    world.store.add(ClipStatus.RENDERED)
    world.service.edit_copy("m1", ClipCopyEdit("Caption của tôi", ("mytag",)))
    preview = world.service.post_preview("m1")
    world.service.approve("m1")
    post = next(iter(world.posts.publications.values()))
    assert preview == post.caption
    assert "Caption của tôi" in preview and "#mytag" in preview
