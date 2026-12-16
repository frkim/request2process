"""Health, configuration, settings, autonomy, KPIs, agents, audit, alerts."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Request as HttpRequest

from .. import config, kpis, policy, settings_service
from ..agents.registry import AGENTS
from ..audit import audit
from ..bus import bus
from ..estate_link import health as remote_health
from ..foundry import foundry
from ..store import store
from .common import ApiError, Identity, identity

router = APIRouter(prefix="/api")


@router.get("/health")
async def health():
    degraded = remote_health["estate"] != "up" or remote_health["partners"] != "up"
    return {
        "status": "degraded" if degraded else "ok", "version": config.VERSION,
        "foundry": {"enabled": foundry.enabled(), "connected": foundry.connected and foundry.enabled(),
                    "endpoint": config.FOUNDRY_OPENAI_ENDPOINT, "project": config.FOUNDRY_PROJECT_ENDPOINT,
                    "models": {"small": config.MODEL_SMALL, "standard": config.MODEL_STANDARD, "multimodal": config.MODEL_STANDARD,
                               "reasoning": config.MODEL_REASONING}},
        "contentSafety": {"enabled": foundry.cs_configured and store.settings.llm_enabled, "connected": foundry.cs_connected},
        "estate": remote_health["estate"], "partners": remote_health["partners"], "startedAt": store.started_at,
    }


@router.get("/config")
async def get_config():
    return policy.config_payload()


@router.get("/settings")
async def get_settings():
    return store.settings.dump()


@router.put("/settings")
async def put_settings(http: HttpRequest, who: Identity = Depends(identity)):
    if who.role in ("viewer", "auditor"):
        raise ApiError(403, "Forbidden", f"Role '{who.role}' cannot change settings")
    try:
        patch = await http.json()
    except ValueError:
        patch = None
    if not isinstance(patch, dict):
        raise ApiError(422, "Invalid body", "A partial Settings object is required")
    return await settings_service.apply(patch, actor=who.user, reason=patch.get("reason") if isinstance(patch.get("reason"), str) else None)


@router.post("/autonomy/{request_type}")
async def autonomy(request_type: str, http: HttpRequest, who: Identity = Depends(identity)):
    if who.role not in ("owner", "admin"):
        raise ApiError(403, "Forbidden", "Only the workstream owner or an admin can pause autonomy (FR-40)")
    if request_type not in policy.PACK["requestTypes"]:
        raise ApiError(404, "Not Found", f"Unknown request type {request_type}")
    try:
        body = await http.json()
    except ValueError:
        body = {}
    reason = (body or {}).get("reason") or ""
    if not str(reason).strip():
        raise ApiError(422, "Reason required", "A non-empty reason is required")
    paused = bool((body or {}).get("paused"))
    out = await settings_service.apply({"autonomyPaused": {request_type: paused}}, actor=who.user, reason=reason)
    audit.append(actor_type="human", actor_id=who.user, action="autonomy.paused" if paused else "autonomy.resumed",
                 detail=request_type, reason=reason)
    return out


@router.get("/kpis")
async def get_kpis():
    return kpis.compute()


@router.get("/agents")
async def agents():
    return {"items": [store.metrics[a["id"]].info(a["id"]) for a in AGENTS]}


@router.get("/audit")
async def get_audit(requestId: Optional[str] = None, limit: int = 300):
    return {"records": [r.dump() for r in audit.query(requestId, max(1, min(limit, 5000)))], "chainValid": audit.verify()}


@router.get("/alerts")
async def alerts(acknowledged: Optional[bool] = None):
    items = [a for a in reversed(store.alerts) if acknowledged is None or a.acknowledged == acknowledged]
    return {"items": [a.dump() for a in items]}


@router.post("/alerts/{alert_id}/ack")
async def ack(alert_id: str, who: Identity = Depends(identity)):
    for a in store.alerts:
        if a.alert_id == alert_id:
            a.acknowledged = True
            audit.append(actor_type="human", actor_id=who.user, action="alert.acknowledged", detail=a.title,
                         request_id=a.request_id)
            bus.publish("alert.updated", a.dump())
            return a.dump()
    raise ApiError(404, "Not Found", f"Alert {alert_id} not found")
