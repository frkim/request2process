"""Requests, commands and approvals."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Request as HttpRequest

from .. import workflow
from ..models import CommandBody
from ..store import store
from ..util import norm
from .common import ApiError, Identity, identity

router = APIRouter(prefix="/api")


def _match(value: Optional[str], wanted: Optional[str]) -> bool:
    if not wanted:
        return True
    return (value or "") in {w.strip() for w in wanted.split(",") if w.strip()}


@router.get("/requests")
async def list_requests(state: Optional[str] = None, requestType: Optional[str] = None, channel: Optional[str] = None,
                        requesterType: Optional[str] = None, processPattern: Optional[str] = None,
                        autonomyLevel: Optional[str] = None, entity: Optional[str] = None, workstream: Optional[str] = None,
                        slaStatus: Optional[str] = None, q: Optional[str] = None, limit: int = 200):
    items = []
    qn = norm(q) if q else None
    for r in store.ordered():
        r.refresh()
        if not (_match(r.state, state) and _match(r.request_type, requestType) and _match(r.channel, channel)
                and _match(r.requester.type, requesterType) and _match(r.process_pattern, processPattern)
                and _match(r.autonomy_level, autonomyLevel) and _match(r.entity, entity)
                and _match(r.workstream, workstream) and _match(r.sla_status, slaStatus)):
            continue
        if qn and qn not in norm(" ".join([r.request_id, r.subject, r.requester.name, r.requester.address,
                                           r.sor_reference or "", r.requester.party_id or ""])):
            continue
        items.append(r)
    return {"items": [r.summary() for r in items[: max(1, min(limit, 1000))]], "total": len(items)}


def _get(rid: str):
    req = store.requests.get(rid)
    if req is None:
        raise ApiError(404, "Not Found", f"Request {rid} not found")
    return req


@router.get("/requests/{rid}")
async def get_request(rid: str):
    return _get(rid).detail()


@router.post("/requests/{rid}/commands")
async def post_command(rid: str, http: HttpRequest, who: Identity = Depends(identity)):
    req = _get(rid)
    try:
        payload = await http.json()
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise ApiError(422, "Invalid body", "A JSON object {command, reason} is required")
    body = CommandBody.model_validate({k: v for k, v in payload.items() if k in ("command", "reason", "instruction", "assignee")})
    try:
        out = await workflow.command(req, body, who.user, who.role)
    except workflow.CommandError as exc:
        raise ApiError(exc.status, exc.title, exc.detail) from exc
    except workflow.IllegalTransition as exc:
        raise ApiError(409, "Illegal transition", str(exc)) from exc
    return out.detail()


@router.get("/approvals")
async def approvals():
    items = [r for r in store.ordered() if r.state in ("AwaitingApproval", "Escalated", "Failed")]
    return {"items": [r.summary() for r in items]}
