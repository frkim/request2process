"""Settings changes, propagated to the estate and partner services (latency, failure injection)."""
from __future__ import annotations

import asyncio
import logging

from . import capabilities as cap
from . import config
from .audit import audit
from .bus import bus
from .store import store

log = logging.getLogger("r2p.settings")
ESTATE_SYSTEMS = ("erp", "wms", "crm")
PARTNER_SYSTEMS = ("supplier", "carrier")


async def _post(url: str, body: dict) -> None:
    try:
        await cap.post_json(url, body, timeout=5.0)
    except Exception as exc:  # noqa: BLE001
        log.warning("propagation to %s failed: %s", url, exc)


async def apply(patch: dict, actor: str = "system", reason: str | None = None) -> dict:
    s = store.settings
    before = s.dump()
    tasks = []
    for key in ("a2aEnabled", "llmEnabled", "liveTraffic"):
        if key in patch and patch[key] is not None:
            setattr(s, {"a2aEnabled": "a2a_enabled", "llmEnabled": "llm_enabled", "liveTraffic": "live_traffic"}[key], bool(patch[key]))
    if patch.get("demoSpeed") is not None:
        s.demo_speed = max(0.25, min(20.0, float(patch["demoSpeed"])))
    if patch.get("liveTrafficIntervalSec") is not None:
        s.live_traffic_interval_sec = max(5.0, float(patch["liveTrafficIntervalSec"]))
    if patch.get("activeProfile"):
        from .policy import PROFILES
        if patch["activeProfile"] in PROFILES:
            s.active_profile = patch["activeProfile"]
    if isinstance(patch.get("autonomyPaused"), dict):
        for k, v in patch["autonomyPaused"].items():
            s.autonomy_paused[k] = bool(v)
    if patch.get("estateLatencyMs") is not None:
        s.estate_latency_ms = max(0, int(patch["estateLatencyMs"]))
        tasks.append(_post(f"{config.ESTATE_URL}/admin/latency", {"ms": s.estate_latency_ms}))
        tasks.append(_post(f"{config.PARTNERS_URL}/admin/latency", {"ms": s.estate_latency_ms}))
    if isinstance(patch.get("failures"), dict):
        for system, enabled in patch["failures"].items():
            if system in ESTATE_SYSTEMS + PARTNER_SYSTEMS and enabled is not None:
                setattr(s.failures, system, bool(enabled))
                base = config.ESTATE_URL if system in ESTATE_SYSTEMS else config.PARTNERS_URL
                tasks.append(_post(f"{base}/admin/failure", {"system": system, "enabled": bool(enabled)}))
    if tasks:
        await asyncio.gather(*tasks)
    after = s.dump()
    changed = {k: after[k] for k in after if after[k] != before.get(k)}
    if changed:
        audit.append(actor_type="human" if actor != "system" else "system", actor_id=actor, action="settings.changed",
                     detail=", ".join(changed.keys()), reason=reason, inputs=changed)
        bus.publish("settings", after)
    return after


async def set_failure(system: str, enabled: bool, actor: str = "system", reason: str | None = None) -> None:
    await apply({"failures": {system: enabled}}, actor=actor, reason=reason)
