"""Discovery feeds the Discover page: a live channel we do not know yet becomes a suggestion.

``SuggestingDiscovery`` decorates ``LiveDiscovery``; the engine records and clips such streams as
before, the suggestion only lets the user decide whether to follow, ignore or block the channel.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

from vicecut.application.ports import ChannelRepository, Clock, IdFactory, LiveDiscovery
from vicecut.domain.channels import ChannelStatus, FollowedChannel
from vicecut.domain.models import LiveStream

log = logging.getLogger(__name__)
MAX_NOTE_TITLE = 80


def suggestion_note(stream: LiveStream) -> str:
    title = stream.title.strip()
    if len(title) > MAX_NOTE_TITLE:
        title = title[: MAX_NOTE_TITLE - 1] + "…"
    return f"Live with {stream.concurrent_viewers:,} viewers: {title}"


class SuggestingDiscovery:
    def __init__(
        self,
        inner: LiveDiscovery,
        repository: ChannelRepository,
        clock: Clock,
        ids: IdFactory,
    ) -> None:
        self._inner = inner
        self._repository = repository
        self._clock = clock
        self._ids = ids

    def discover(self) -> Sequence[LiveStream]:
        streams = self._inner.discover()
        for stream in streams:
            self._suggest(stream)
        return streams

    def _suggest(self, stream: LiveStream) -> None:
        youtube_id = stream.channel.channel_id
        if not youtube_id or self._repository.has_youtube_channel(youtube_id):
            return  # unknown id, or already followed / ignored / blocked: never ask twice
        self._repository.save(
            FollowedChannel(
                id=self._ids.new_id(),
                channel=stream.channel,
                status=ChannelStatus.SUGGESTED,
                added_at=self._clock.now(),
                note=suggestion_note(stream),
            )
        )
        log.info("suggested %s from discovery", stream.channel.name)
