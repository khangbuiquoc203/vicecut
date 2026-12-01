"""Followed channels: add, change status, priority, remove, import from config."""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from tests.fakes import FakeClock, SequentialIds
from vicecut.application.use_cases.channels import ChannelInput, ChannelService, ChannelServiceDeps
from vicecut.domain.channels import (
    ChannelCommand,
    ChannelStatus,
    ChannelTransitionError,
    FollowedChannel,
)
from vicecut.domain.errors import DomainError, NotFoundError
from vicecut.domain.models import Channel


@dataclass
class InMemoryChannels:
    rows: dict[str, FollowedChannel] = field(default_factory=dict)

    def save(self, channel: FollowedChannel) -> None:
        self.rows[channel.id] = channel

    def get(self, channel_id: str) -> FollowedChannel:
        if channel_id not in self.rows:
            raise NotFoundError(channel_id)
        return self.rows[channel_id]

    def has_youtube_channel(self, youtube_id: str) -> bool:
        return any(c.channel.channel_id == youtube_id for c in self.rows.values())

    def count(self) -> int:
        return len(self.rows)

    def delete(self, channel_id: str) -> None:
        self.get(channel_id)
        del self.rows[channel_id]


@pytest.fixture
def repo() -> InMemoryChannels:
    return InMemoryChannels()


@pytest.fixture
def service(repo: InMemoryChannels) -> ChannelService:
    return ChannelService(ChannelServiceDeps(repo, FakeClock(), SequentialIds("ch")))


def test_add_follows_the_channel_and_refuses_duplicates(
    service: ChannelService, repo: InMemoryChannels
) -> None:
    added = service.add(ChannelInput("https://www.youtube.com/@dotest/live", ""))
    assert added.status is ChannelStatus.FOLLOWING and added.channel.handle == "@dotest"
    assert added.channel.name == "dotest" and repo.rows[added.id] == added
    named = service.add(ChannelInput("@meo", "  Mèo Lười  "))
    assert named.channel.name == "Mèo Lười"
    with pytest.raises(DomainError):
        service.add(ChannelInput("@dotest", "again"))
    with pytest.raises(DomainError):
        service.add(ChannelInput("not a channel!", ""))


def test_status_priority_and_remove(service: ChannelService, repo: InMemoryChannels) -> None:
    channel = service.add(ChannelInput("@dotest", ""))
    assert service.change_status(channel.id, ChannelCommand.PAUSE).status is ChannelStatus.PAUSED
    assert (
        service.change_status(channel.id, ChannelCommand.FOLLOW).status is ChannelStatus.FOLLOWING
    )
    assert service.change_status(channel.id, ChannelCommand.BLOCK).status is ChannelStatus.BLOCKED
    with pytest.raises(ChannelTransitionError):
        service.change_status(channel.id, ChannelCommand.PAUSE)
    assert service.set_priority(channel.id, 5).priority == 5
    with pytest.raises(DomainError):
        service.set_priority(channel.id, 9)
    service.remove(channel.id)
    assert repo.rows == {}
    with pytest.raises(NotFoundError):
        service.remove(channel.id)


def test_import_watchlist_only_into_an_empty_list(
    service: ChannelService, repo: InMemoryChannels
) -> None:
    config = (Channel("UC1234567890123456789012", "@a", "A"), Channel("@b", "@b", "B"))
    assert service.import_watchlist(config) == 2
    assert {c.channel.name for c in repo.rows.values()} == {"A", "B"}
    assert service.import_watchlist((Channel("@c", "@c", "C"),)) == 0
    assert repo.count() == 2
