"""Scenarios, demo reset, test intake, assistant, mailbox, estate proxy, SSE stream."""
from __future__ import annotations

import asyncio
import json
import time

from fastapi import APIRouter, Depends, Request as HttpRequest
from fastapi.responses import JSONResponse, StreamingResponse

from .. import assistant, capabilities, estate_link, scenarios, workflow
from ..audit import audit
from ..bus import bus, toast
from ..models import IntakeBody
from ..store import store
from ..util import now_iso
from .common import ApiError, Identity, identity

router = APIRouter(prefix="/api")


@router.get("/scenarios")
async def list_scenarios():
    return {"items": scenarios.listing()}


@router.post("/scenarios/{sid}/run")
async def run_scenario(sid: str, http: HttpRequest, who: Identity = Depends(identity)):
    sid = sid.upper()
    if sid not in scenarios.SCENARIO_BY_ID:
        raise ApiError(404, "Not Found", f"Unknown scenario {sid}")
    try:
        body = await http.json()
    except ValueError:
        body = {}
    body = body if isinstance(body, dict) else {}
    variant = body.get("variant") or None
    prof = body.get("profile") or None
    from ..policy import PROFILES
    if prof and prof not in PROFILES:
        raise ApiError(422, "Unknown profile", f"Profile {prof} does not exist")
    if variant and variant not in scenarios.SCENARIO_BY_ID[sid]["variants"]:
        raise ApiError(422, "Unknown variant", f"Variant {variant} is not defined for {sid}")
    rid = await scenarios.run(sid, variant, prof)
    audit.append(actor_type="human", actor_id=who.user, action="scenario.run", request_id=rid,
                 detail=f"{sid}{'/' + variant if variant else ''} under {prof or store.settings.active_profile}")
    return {"requestId": rid}


async def reset_all() -> dict:
    t0 = time.perf_counter()
    for r in list(store.requests.values()):
        if r._task is not None and not r._task.done():
            r._task.cancel()
    if store.s6_clear_task is not None and not store.s6_clear_task.done():
        store.s6_clear_task.cancel()
    remote = await estate_link.reset_remote()
    capabilities.reset_cards()
    store.reset()
    audit.reset()
    from .. import history
    from .. import config
    if config.SEED_HISTORY:
        history.seed()
    audit.append(actor_type="system", actor_id="demo", action="demo.reset", detail="Estate, partners and API state reset",
                 inputs={"remote": remote})
    bus.publish("settings", store.settings.dump())
    bus.kpis_dirty = True
    toast("info", "Demo reset", "Estate, partners and control tower state regenerated")
    return {"ok": True, "durationMs": int((time.perf_counter() - t0) * 1000)}


@router.post("/demo/reset")
async def demo_reset(who: Identity = Depends(identity)):
    if who.role in ("viewer", "auditor"):
        raise ApiError(403, "Forbidden", "Role cannot reset the demo")
    return await reset_all()


@router.post("/intake/test")
async def intake_test(body: IntakeBody):
    req, dup, linked = workflow.create_request(channel=body.channel, sender=body.from_, display_name=body.display_name,
                                               subject=body.subject, body=body.body,
                                               attachments=[{"name": a.name, "contentType": a.content_type, "text": a.text,
                                                             "pages": a.pages} for a in body.attachments],
                                               thread_id=body.thread_id)
    return {"requestId": req.request_id, "duplicate": dup, "linkedTo": linked}


@router.post("/assistant/ask")
async def ask(http: HttpRequest, who: Identity = Depends(identity)):
    try:
        body = await http.json()
    except ValueError:
        body = {}
    q = (body or {}).get("question") or ""
    if not q.strip():
        raise ApiError(422, "Question required", "question must not be empty")
    out = await assistant.ask(q, (body or {}).get("language") or "fr", http.headers.get("x-correlation-id") or "")
    audit.append(actor_type="human", actor_id=who.user, action="assistant.ask", detail=q[:200],
                 inputs={"model": out.get("model"), "references": [r["requestId"] for r in out["references"]]})
    return out


@router.get("/mailbox")
async def mailbox():
    return {"items": [m.dump() for m in reversed(store.mailbox)]}


@router.get("/estate/systems")
async def estate_systems():
    return await estate_link.systems()


@router.get("/estate/{system}/{collection}")
async def estate_collection(system: str, collection: str, limit: int = 200):
    status, data = await estate_link.collection(system, collection, limit)
    return JSONResponse(data, status_code=status)


@router.get("/stream")
async def stream(http: HttpRequest):
    q = bus.subscribe()

    async def gen():
        try:
            yield f"event: hello\ndata: {json.dumps({'serverTime': now_iso(), 'settings': store.settings.dump()})}\n\n"
            while True:
                if await http.is_disconnected():
                    break
                try:
                    event, data = await asyncio.wait_for(q.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                yield f"event: {event}\ndata: {json.dumps(data, default=str, ensure_ascii=False)}\n\n"
        finally:
            bus.unsubscribe(q)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"})
