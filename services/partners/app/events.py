"""Server-sent events: `estate.changed` on every record creation or update."""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import AsyncIterator

PING_INTERVAL_SECONDS = 15.0


class EventBus:
    def __init__(self) -> None:
        self._subscribers: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = set()
        self._lock = threading.Lock()

    def publish(self, system: str, collection: str, record_id: str, action: str, at: str) -> None:
        payload = {"system": system, "collection": collection, "id": record_id, "action": action, "at": at}
        with self._lock:
            subscribers = list(self._subscribers)
        for loop, queue in subscribers:
            try:
                loop.call_soon_threadsafe(self._offer, queue, payload)
            except RuntimeError:  # loop closed
                self.unsubscribe((loop, queue))

    @staticmethod
    def _offer(queue: asyncio.Queue, payload: dict) -> None:
        if not queue.full():
            queue.put_nowait(payload)

    def subscribe(self) -> tuple[asyncio.AbstractEventLoop, asyncio.Queue]:
        subscriber = (asyncio.get_running_loop(), asyncio.Queue(maxsize=1000))
        with self._lock:
            self._subscribers.add(subscriber)
        return subscriber

    def unsubscribe(self, subscriber) -> None:
        with self._lock:
            self._subscribers.discard(subscriber)

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)

    async def stream(self, ping_interval: float = PING_INTERVAL_SECONDS) -> AsyncIterator[str]:
        subscriber = self.subscribe()
        _, queue = subscriber
        try:
            yield ": connected\n\n"
            while True:
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=ping_interval)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                yield f"event: estate.changed\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
        finally:
            self.unsubscribe(subscriber)


bus = EventBus()
