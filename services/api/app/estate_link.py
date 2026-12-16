"""Links to the simulated estate and partners: health probes, SSE forwarding, screen proxy, reset."""
from __future__ import annotations

import asyncio
import json
import logging

import httpx

from . import capabilities as cap
from . import config
from .bus import bus

log = logging.getLogger("r2p.estate")
health = {"estate": "down", "partners": "down"}


async def probe() -> None:
    async def one(name: str, url: str) -> None:
        try:
            r = await cap.client().get(f"{url}/health", timeout=2.5)
            health[name] = "up" if r.status_code == 200 else "down"
        except httpx.HTTPError:
            health[name] = "down"
    await asyncio.gather(one("estate", config.ESTATE_URL), one("partners", config.PARTNERS_URL))


async def probe_loop() -> None:
    while True:
        try:
            await probe()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            pass
        await asyncio.sleep(10)


async def forward_events(name: str, base: str) -> None:
    """Forward estate/partners SSE `estate.changed` events to /api/stream, reconnecting forever."""
    while True:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(None, connect=3.0)) as http:
                async with http.stream("GET", f"{base}/events", headers={"Accept": "text/event-stream"}) as resp:
                    if resp.status_code != 200:
                        raise httpx.HTTPError(f"HTTP {resp.status_code}")
                    event, data_lines = None, []
                    async for line in resp.aiter_lines():
                        if line == "":
                            if data_lines and (event in (None, "estate.changed")):
                                try:
                                    payload = json.loads("\n".join(data_lines))
                                    if isinstance(payload, dict) and payload.get("system"):
                                        bus.publish("estate.changed", payload)
                                except ValueError:
                                    pass
                            event, data_lines = None, []
                        elif line.startswith(":"):
                            continue
                        elif line.startswith("event:"):
                            event = line[6:].strip()
                        elif line.startswith("data:"):
                            data_lines.append(line[5:].strip())
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            log.debug("%s event stream disconnected: %s", name, exc)
        await asyncio.sleep(3)


async def systems() -> list[dict]:
    out: list[dict] = []
    for base in (config.ESTATE_URL, config.PARTNERS_URL):
        try:
            data = await cap.get_json(f"{base}/systems", timeout=4.0)
            if isinstance(data, list):
                out.extend(data)
            elif isinstance(data, dict):
                out.extend(data.get("systems") or data.get("items") or [])
        except Exception:  # noqa: BLE001
            continue
    return out


PARTNER_SYSTEMS = {"supplier", "carrier"}


async def collection(system: str, coll: str, limit: int = 200) -> tuple[int, dict]:
    base = config.PARTNERS_URL if system in PARTNER_SYSTEMS else config.ESTATE_URL
    try:
        r = await cap.client().get(f"{base}/systems/{system}/{coll}", params={"limit": limit}, timeout=6.0)
        return r.status_code, r.json()
    except (httpx.HTTPError, ValueError) as exc:
        return 502, {"type": "about:blank", "title": "Bad Gateway", "status": 502, "detail": f"{system} unreachable: {exc}"}


async def reset_remote() -> dict:
    async def one(url: str):
        try:
            return await cap.post_json(f"{url}/admin/reset", {}, timeout=60.0)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)}
    estate, partners = await asyncio.gather(one(config.ESTATE_URL), one(config.PARTNERS_URL))
    return {"estate": estate, "partners": partners}
