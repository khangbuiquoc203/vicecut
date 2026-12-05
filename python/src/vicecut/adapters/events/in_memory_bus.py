"""In-process event bus (Observer): use cases publish, the SSE endpoint subscribes.

Publishing never blocks or fails because of a subscriber: each subscriber gets the event
through its handler, and a handler that raises is logged and isolated. Handlers must be quick
(the SSE adapter only puts the event on a per-client queue). Every event gets an increasing
sequence number, used as the SSE ``id`` for ``Last-Event-ID`` resumption.
"""

from __future__ import annotations

import itertools
import logging
import threading
from collections import deque
from collections.abc import Callable

from vicecut.application.events import IntegrationEvent
from vicecut.application.ports import SequencedEvent

log = logging.getLogger(__name__)
Handler = Callable[[SequencedEvent], None]


class InMemoryEventBus:
    def __init__(self, history: int = 500) -> None:
        self._handlers: dict[int, Handler] = {}
        self._ids = itertools.count(1)
        self._seq = itertools.count(1)
        self._recent: deque[SequencedEvent] = deque(maxlen=history)
        self._lock = threading.Lock()

    def publish(self, event: IntegrationEvent) -> None:
        with self._lock:
            sequenced = SequencedEvent(next(self._seq), event)
            self._recent.append(sequenced)
            handlers = list(self._handlers.values())
        for handler in handlers:
            try:
                handler(sequenced)
            except Exception:  # a broken subscriber must not break the publisher
                log.exception("event subscriber failed on %s", event.name)

    def subscribe(self, handler: Handler) -> Callable[[], None]:
        with self._lock:
            key = next(self._ids)
            self._handlers[key] = handler

        def unsubscribe() -> None:
            with self._lock:
                self._handlers.pop(key, None)

        return unsubscribe

    def since(self, seq: int) -> list[SequencedEvent]:
        """Events after ``seq`` still in the recent history (for SSE reconnects)."""
        with self._lock:
            return [e for e in self._recent if e.seq > seq]
