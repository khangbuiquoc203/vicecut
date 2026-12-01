"""What the engine is recording right now: the read model behind the Live page.

The supervisor writes (session started / ended), the detector's sink counts moments, and the web
reads a snapshot. It lives in memory on purpose: a session cannot outlive the process.
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, replace
from datetime import datetime

from vicecut.application.ports import Clock
from vicecut.domain.models import LiveStream


@dataclass(frozen=True, slots=True)
class ActiveSession:
    video_id: str
    channel_name: str
    title: str
    url: str
    viewers: int
    auto_discovered: bool
    started_at: datetime
    moments: int = 0
    buffer_bytes: int = 0  # the recording ring buffer on disk
    chat_per_min: float = 0.0  # chat messages in the last minute


_RATE_WINDOW_S = 60.0


class LiveBoard:
    """Also the sink for the live activity numbers (``chat_message``, ``buffer_measured``)."""

    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._sessions: dict[str, ActiveSession] = {}
        self._chat: dict[str, deque[datetime]] = {}

    def chat_message(self, video_id: str) -> None:
        now = self._clock.now()
        with self._lock:
            seen = self._chat.setdefault(video_id, deque())
            seen.append(now)
            self._trim(seen, now)

    def buffer_measured(self, video_id: str, size_bytes: int) -> None:
        with self._lock:
            session = self._sessions.get(video_id)
            if session is not None:
                self._sessions[video_id] = replace(session, buffer_bytes=size_bytes)

    def _trim(self, seen: deque[datetime], now: datetime) -> None:
        while seen and (now - seen[0]).total_seconds() > _RATE_WINDOW_S:
            seen.popleft()

    def started(self, stream: LiveStream) -> None:
        session = ActiveSession(
            video_id=stream.video_id,
            channel_name=stream.channel.name,
            title=stream.title,
            url=stream.url,
            viewers=stream.concurrent_viewers,
            auto_discovered=stream.channel.auto_discovered,
            started_at=self._clock.now(),
        )
        with self._lock:
            self._sessions[stream.video_id] = session

    def moment_detected(self, video_id: str) -> None:
        with self._lock:
            session = self._sessions.get(video_id)
            if session is not None:
                self._sessions[video_id] = replace(session, moments=session.moments + 1)

    def ended(self, video_id: str) -> None:
        with self._lock:
            self._sessions.pop(video_id, None)
            self._chat.pop(video_id, None)

    def clear(self) -> None:
        with self._lock:
            self._sessions.clear()
            self._chat.clear()

    def snapshot(self) -> tuple[ActiveSession, ...]:
        """Longest-running first."""
        now = self._clock.now()
        with self._lock:
            rated = [self._with_rate(s, now) for s in self._sessions.values()]
        return tuple(sorted(rated, key=lambda s: s.started_at))

    def _with_rate(self, session: ActiveSession, now: datetime) -> ActiveSession:
        seen = self._chat.get(session.video_id)
        if not seen:
            return session
        self._trim(seen, now)
        return replace(session, chat_per_min=float(len(seen)))
