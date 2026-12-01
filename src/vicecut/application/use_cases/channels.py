"""Use cases: the streamers Studio watches: add, follow/pause/block, priority.

Status changes go through ``FollowedChannel`` (table-driven, ``domain.channels``). The engine reads
the followed channels on every tick through ``WatchlistSource``, so changes apply without restart.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from vicecut.application.ports import ChannelRepository, Clock, IdFactory
from vicecut.domain.channels import (
    ChannelCommand,
    ChannelStatus,
    FollowedChannel,
    parse_channel_ref,
)
from vicecut.domain.errors import DomainError
from vicecut.domain.models import Channel

_COMMANDS: Mapping[ChannelCommand, Callable[[FollowedChannel], FollowedChannel]] = MappingProxyType(
    {
        ChannelCommand.FOLLOW: FollowedChannel.follow,
        ChannelCommand.PAUSE: FollowedChannel.pause,
        ChannelCommand.IGNORE: FollowedChannel.ignore,
        ChannelCommand.BLOCK: FollowedChannel.block,
        ChannelCommand.SUGGEST: FollowedChannel.suggest,
    }
)


@dataclass(frozen=True, slots=True)
class ChannelInput:
    """``ref``: @handle, channel URL or UC… id. ``name``: display name, blank = the handle."""

    ref: str
    name: str


@dataclass(frozen=True, slots=True)
class ChannelServiceDeps:
    repository: ChannelRepository
    clock: Clock
    ids: IdFactory


class ChannelService:
    def __init__(self, deps: ChannelServiceDeps) -> None:
        self._deps = deps

    def add(self, request: ChannelInput) -> FollowedChannel:
        ref = parse_channel_ref(request.ref)
        if self._deps.repository.has_youtube_channel(ref.channel_id):
            raise DomainError(f"{ref.handle} is already in your list")
        name = request.name.strip() or ref.handle.lstrip("@")
        return self._follow(Channel(ref.channel_id, ref.handle, name))

    def change_status(self, channel_id: str, command: ChannelCommand) -> FollowedChannel:
        changed = _COMMANDS[command](self._deps.repository.get(channel_id))
        self._deps.repository.save(changed)
        return changed

    def set_priority(self, channel_id: str, priority: int) -> FollowedChannel:
        changed = self._deps.repository.get(channel_id).with_priority(priority)
        self._deps.repository.save(changed)
        return changed

    def remove(self, channel_id: str) -> None:
        self._deps.repository.delete(channel_id)

    def import_watchlist(self, channels: Sequence[Channel]) -> int:
        """First Studio run: copy ``config.toml``'s watchlist (only into an empty list)."""
        if self._deps.repository.count():
            return 0
        for channel in channels:
            self._follow(channel)
        return len(channels)

    def _follow(self, channel: Channel) -> FollowedChannel:
        followed = FollowedChannel(
            id=self._deps.ids.new_id(),
            channel=channel,
            status=ChannelStatus.FOLLOWING,
            added_at=self._deps.clock.now(),
        )
        self._deps.repository.save(followed)
        return followed
