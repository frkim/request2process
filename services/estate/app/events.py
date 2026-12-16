"""Asyncio pub/sub for `estate.changed` server-sent events."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, AsyncIterator

log = logging.getLogger("estate.events")

PING_INTERVAL_SECONDS = 15.0


class EventBus:
    def __init__(self, max_queue: int = 1000) -> None:
        self._subscribers: set[asyncio.Queue[tuple[str, dict[str, Any]]]] = set()
        self._max_queue = max_queue

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)

    def subscribe(self) -> asyncio.Queue[tuple[str, dict[str, Any]]]:
        queue: asyncio.Queue[tuple[str, dict[str, Any]]] = asyncio.Queue(maxsize=self._max_queue)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[tuple[str, dict[str, Any]]]) -> None:
        self._subscribers.discard(queue)

    def publish(self, event: str, data: dict[str, Any]) -> None:
        for queue in list(self._subscribers):
            try:
                queue.put_nowait((event, data))
            except asyncio.QueueFull:
                log.warning("SSE subscriber queue full, dropping event %s", event)

    def publish_changes(self, changes: list[dict[str, Any]]) -> None:
        for change in changes:
            self.publish("estate.changed", change)


def format_sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def sse_stream(
    bus: EventBus, is_disconnected, ping_interval: float = PING_INTERVAL_SECONDS
) -> AsyncIterator[str]:
    queue = bus.subscribe()
    try:
        yield "retry: 3000\n: connected\n\n"
        while True:
            try:
                event, data = await asyncio.wait_for(queue.get(), timeout=ping_interval)
                yield format_sse(event, data)
            except asyncio.TimeoutError:
                if await is_disconnected():
                    break
                yield ": ping\n\n"
    finally:
        bus.unsubscribe(queue)


bus = EventBus()
