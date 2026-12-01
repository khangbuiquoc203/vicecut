"""What the engine watches: the live collector, its discovery, and the board of active sessions."""

from __future__ import annotations

from functools import cached_property
from typing import TYPE_CHECKING

from vicecut.adapters.youtube.cookies import CookieExtractor, SecretCookies
from vicecut.adapters.youtube.ytdlp import YtDlpLiveFinder
from vicecut.application.live import (
    ChannelBackoff,
    LiveStreamCollector,
    LiveSupervisor,
    SessionStarter,
    StaticWatchlist,
    WatchSettings,
)
from vicecut.application.live_board import LiveBoard
from vicecut.application.ports import LiveDiscovery
from vicecut.application.use_cases.suggestions import SuggestingDiscovery
from vicecut.bootstrap.factories.live_parts import SettingsDiscovery
from vicecut.domain.retry import RetryPolicy

if TYPE_CHECKING:  # the container builds this class; import it back for typing only
    from vicecut.bootstrap.container import Container


class WatchingParts:
    """Reads the container lazily: Studio sets its watchlist and channel repository after the
    container exists, but before the engine (and so this object) is first used."""

    def __init__(self, container: Container) -> None:
        self._c = container

    @cached_property
    def cookies(self) -> SecretCookies:
        return SecretCookies(self._c.secrets)

    @cached_property
    def extract(self) -> CookieExtractor:
        """yt-dlp calls carry the user's own YouTube cookies when they set them in Settings."""
        return CookieExtractor(self.cookies)

    @cached_property
    def board(self) -> LiveBoard:
        return LiveBoard(self._c.clock)

    @cached_property
    def collector(self) -> LiveStreamCollector:
        c = self._c
        blocked = frozenset(c.config.discovery.blocked_channel_ids)
        settings = WatchSettings(c.watchlist_source or StaticWatchlist(c.watchlist), blocked)
        # Per-channel backoff on yt-dlp/HTTP failures (1 min doubling up to 30 min).
        backoff = ChannelBackoff(RetryPolicy(base_delay_s=60, max_delay_s=1800), c.clock)
        finder = YtDlpLiveFinder(self.extract)
        return LiveStreamCollector(finder, self._discovery(), settings, backoff)

    def supervisor(self, start_session: SessionStarter) -> LiveSupervisor:
        provider = self._c.settings_provider

        def max_sessions() -> int:
            return provider.current().live.max_sessions

        return LiveSupervisor(self.collector, max_sessions, start_session, self.board)

    def _discovery(self) -> LiveDiscovery:
        discovery: LiveDiscovery = SettingsDiscovery(self._c.settings_provider, self.extract)
        if self._c.channel_repository is None:
            return discovery
        return SuggestingDiscovery(
            discovery, self._c.channel_repository, self._c.clock, self._c.ids
        )
