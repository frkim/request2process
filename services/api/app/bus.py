"""In-process pub/sub feeding the SSE stream."""
from __future__ import annotations

import asyncio
from typing import Any


class Bus:
    def __init__(self) -> None:
        self.subscribers: set[asyncio.Queue] = set()
        self.kpis_dirty = True

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=2000)
        self.subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self.subscribers.discard(q)

    def publish(self, event: str, data: Any) -> None:
        for q in list(self.subscribers):
            try:
                q.put_nowait((event, data))
            except asyncio.QueueFull:
                pass
        if event in ("request.upserted", "alert.raised"):
            self.kpis_dirty = True


bus = Bus()


def emit_request(req) -> None:
    req.touch()
    bus.publish("request.upserted", req.summary())


def emit_step(req, step) -> None:
    bus.publish("request.step", {"requestId": req.request_id, "step": step.dump()})


def toast(level: str, title: str, detail: str = "", request_id: str | None = None) -> None:
    data = {"level": level, "title": title, "detail": detail}
    if request_id:
        data["requestId"] = request_id
    bus.publish("toast", data)
