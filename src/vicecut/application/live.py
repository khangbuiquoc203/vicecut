"""Use cases for live operation: watching channels and running one session per live stream."""

from __future__ import annotations

import logging
import random
import threading
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from vicecut.application.detect import MomentDetector
from vicecut.application.live_board import LiveBoard
from vicecut.application.ports import (
    Clock,
    LiveChatSource,
    LiveDiscovery,
    LiveFinder,
    Recorder,
    WatchlistSource,
)
from vicecut.domain.errors import ExternalServiceError
from vicecut.domain.models import Channel, ChatMessage, LiveStream, MomentCandidate
from vicecut.domain.retry import BackoffState, RetryPolicy

log = logging.getLogger(__name__)


class SessionHandle(Protocol):
    """A running live session (thread, process…). The application does not care which."""

    def is_alive(self) -> bool: ...

    def stop(self) -> None: ...

    def join(self, timeout: float) -> None: ...  # wait at most ``timeout`` s after ``stop()``


SessionStarter = Callable[[LiveStream], SessionHandle]


class ChatActivity(Protocol):
    def chat_message(self, video_id: str) -> None: ...


class LiveSession:
    """Records one live stream and pushes detected moments to ``sink`` until stopped."""

    def __init__(
        self,
        chat: LiveChatSource,
        recorder: Recorder,
        detector: MomentDetector,
        sink: Callable[[MomentCandidate], None],
        activity: ChatActivity | None = None,
    ) -> None:
        self._activity = activity
        self._chat = chat
        self._recorder = recorder
        self._detector = detector
        self._sink = sink

    def run(self, stream: LiveStream, stop: threading.Event) -> None:
        log.info("session start %s (%s)", stream.channel.name, stream.video_id)
        try:
            self._recorder.start(stream)
            messages = self._counted(stream, self._chat.messages(stream, stop))
            for candidate in self._detector.detect(stream, messages):
                self._sink(candidate)
                if stop.is_set():
                    break
        except ExternalServiceError as exc:
            log.warning("session %s ended with error: %s", stream.video_id, exc)
        finally:
            self._recorder.stop(stream)
            log.info("session end %s", stream.video_id)

    def _counted(
        self, stream: LiveStream, messages: Iterable[ChatMessage]
    ) -> Iterator[ChatMessage]:
        for message in messages:
            if self._activity is not None:
                self._activity.chat_message(stream.video_id)
            yield message


@dataclass(frozen=True, slots=True)
class StaticWatchlist:
    """A fixed watchlist (``config.toml`` for the CLI, tests)."""

    channels: tuple[Channel, ...]

    def followed(self) -> Sequence[Channel]:
        return self.channels

    def blocked_ids(self) -> frozenset[str]:
        return frozenset()


@dataclass(frozen=True, slots=True)
class WatchSettings:
    watchlist: WatchlistSource
    blocked_channel_ids: frozenset[str] = frozenset()


DISCOVERY_KEY = "<discovery>"


class ChannelBackoff:
    """Per-key exponential backoff with jitter after yt-dlp / HTTP 429 failures."""

    def __init__(
        self,
        policy: RetryPolicy,
        clock: Clock,
        random_unit: Callable[[], float] = random.random,
    ) -> None:
        self._policy = policy
        self._clock = clock
        self._random_unit = random_unit
        self._states: dict[str, BackoffState] = {}

    def ready(self, key: str) -> bool:
        return self._states.get(key, BackoffState()).ready(self._clock.now())

    def failed(self, key: str) -> datetime:
        """Record a failure; returns when ``key`` may be tried again."""
        state = self._states.get(key, BackoffState())
        state = state.record_failure(self._policy, self._clock.now(), self._random_unit())
        self._states[key] = state
        return state.retry_at or self._clock.now()

    def succeeded(self, key: str) -> None:
        self._states.pop(key, None)


class LiveStreamCollector:
    """Finds what is live now: watchlist channels first, then discovered streams.

    With a ``ChannelBackoff``, a channel (or discovery) whose check failed is skipped until its
    backoff expires instead of hammering YouTube on every tick.
    """

    def __init__(
        self,
        finder: LiveFinder,
        discovery: LiveDiscovery | None,
        settings: WatchSettings,
        backoff: ChannelBackoff | None = None,
    ) -> None:
        self._finder = finder
        self._discovery = discovery
        self._settings = settings
        self._backoff = backoff

    def live_streams(self) -> list[LiveStream]:
        """Deduplicated; watchlist before discovered, then by viewer count."""
        found = {s.video_id: s for s in self._discovered()}
        found.update({s.video_id: s for s in self._watchlist_live()})
        blocked = self._settings.blocked_channel_ids | self._settings.watchlist.blocked_ids()
        allowed = (s for s in found.values() if s.channel.channel_id not in blocked)
        return sorted(allowed, key=lambda s: (s.channel.auto_discovered, -s.concurrent_viewers))

    def _watchlist_live(self) -> Sequence[LiveStream]:
        streams: list[LiveStream] = []
        for channel in self._settings.watchlist.followed():
            if not self._ready(channel.channel_id):
                continue
            try:
                stream = self._finder.find_live(channel)
            except ExternalServiceError as exc:
                self._failed(channel.channel_id, f"live check for {channel.handle}", exc)
                continue
            self._succeeded(channel.channel_id)
            if stream is not None:
                streams.append(stream)
        return streams

    def _discovered(self) -> Sequence[LiveStream]:
        if self._discovery is None or not self._ready(DISCOVERY_KEY):
            return ()
        try:
            streams = self._discovery.discover()
        except ExternalServiceError as exc:
            self._failed(DISCOVERY_KEY, "discovery", exc)
            return ()
        self._succeeded(DISCOVERY_KEY)
        return streams

    def _ready(self, key: str) -> bool:
        return self._backoff is None or self._backoff.ready(key)

    def _failed(self, key: str, what: str, exc: ExternalServiceError) -> None:
        if self._backoff is None:
            log.warning("%s failed: %s", what, exc)
            return
        retry_at = self._backoff.failed(key)
        log.warning("%s failed (retry after %s): %s", what, retry_at.isoformat(), exc)

    def _succeeded(self, key: str) -> None:
        if self._backoff is not None:
            self._backoff.succeeded(key)


class LiveSupervisor:
    """On each tick: start sessions for newly live streams, forget finished ones."""

    def __init__(
        self,
        collector: LiveStreamCollector,
        max_sessions: Callable[[], int],
        start_session: SessionStarter,
        board: LiveBoard | None = None,
    ) -> None:
        self._collector = collector
        self._max_sessions = max_sessions  # read every tick
        self._start_session = start_session
        self._board = board
        self._sessions: dict[str, SessionHandle] = {}

    @property
    def active_video_ids(self) -> frozenset[str]:
        return frozenset(self._sessions)

    def tick(self) -> None:
        self._forget_finished()
        for stream in self._collector.live_streams():
            if len(self._sessions) >= self._max_sessions():
                break
            if stream.video_id not in self._sessions:
                self._sessions[stream.video_id] = self._start_session(stream)
                if self._board is not None:
                    self._board.started(stream)

    def stop_all(self) -> list[SessionHandle]:
        """Signal every session to stop; returns them so the caller can wait for them."""
        handles = list(self._sessions.values())
        for handle in handles:
            handle.stop()
        self._sessions.clear()
        if self._board is not None:
            self._board.clear()
        return handles

    def _forget_finished(self) -> None:
        for video_id in [v for v, h in self._sessions.items() if not h.is_alive()]:
            del self._sessions[video_id]
            if self._board is not None:
                self._board.ended(video_id)
