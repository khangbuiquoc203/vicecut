"""Server-Sent Events: one bounded queue per client fed by the event bus (the bus thread never
waits for a slow browser), a heartbeat every 15 s, and resumption via ``Last-Event-ID``."""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator

from fastapi import Request

from vicecut.adapters.events.in_memory_bus import InMemoryEventBus
from vicecut.application.ports import Clock, SequencedEvent

HEARTBEAT_S = 15.0
_QUEUE_SIZE = 1000


def format_event(sequenced: SequencedEvent, ts: str) -> str:
    data = json.dumps({"ts": ts, "payload": dict(sequenced.event.payload)}, ensure_ascii=False)
    return f"id: {sequenced.seq}\nevent: {sequenced.event.name}\ndata: {data}\n\n"


async def event_stream(
    request: Request, bus: InMemoryEventBus, clock: Clock, since: int
) -> AsyncIterator[str]:
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[SequencedEvent] = asyncio.Queue(maxsize=_QUEUE_SIZE)

    def deliver(event: SequencedEvent) -> None:
        loop.call_soon_threadsafe(_offer, queue, event)

    unsubscribe = bus.subscribe(deliver)
    try:
        yield "retry: 3000\n\n"
        for missed in bus.since(since) if since else []:
            yield format_event(missed, clock.now().isoformat())
        while not await request.is_disconnected():
            try:
                event = await asyncio.wait_for(queue.get(), timeout=HEARTBEAT_S)
            except TimeoutError:
                yield ": heartbeat\n\n"
                continue
            yield format_event(event, clock.now().isoformat())
    finally:
        unsubscribe()


def _offer(queue: asyncio.Queue[SequencedEvent], event: SequencedEvent) -> None:
    """Drop the event for this client if it is hopelessly behind (it can refetch on reconnect)."""
    with contextlib.suppress(asyncio.QueueFull):
        queue.put_nowait(event)
