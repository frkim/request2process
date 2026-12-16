"""A2A plumbing: agent cards and the JSON-RPC 2.0 `message/send` / `tasks/get` endpoint."""

from __future__ import annotations

import json
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .store import BusinessError, Store, utc_now_iso

PROTOCOL_VERSION = "0.3.0"
AGENT_VERSION = "1.0.0"

# JSON-RPC 2.0 standard codes, A2A TaskNotFound, and the demo's business error code.
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
TASK_NOT_FOUND = -32001
BUSINESS_ERROR = -32000
MAX_TASKS = 2000

AGENTS: dict[str, dict[str, Any]] = {
    "supplier": {
        "name": "Voltis Industrie — supplier agent",
        "description": "Supplier agent of Voltis Industrie (supplier S-500). Quotes price, quantity and delivery "
                       "date for Voltis references and confirms purchase orders.",
        "provider": {"organization": "Voltis Industrie", "url": "https://voltis-industrie.example"},
        "skills": [
            {"id": "quote", "name": "Quote",
             "description": "Quote unit price, delivery date and validity for a quantity of a SKU delivered to a site. "
                            "Arguments: {sku, quantity, deliverTo}.",
             "tags": ["quote", "price", "lead-time", "procurement"],
             "examples": ['{"skill":"quote","sku":"VLT-DJ16-1P","quantity":500,"deliverTo":"LYS"}']},
            {"id": "confirm_po", "name": "Confirm purchase order",
             "description": "Return the supplier confirmation of a purchase order: confirmed date, quantity and "
                            "status (confirmed or delayed). Arguments: {poId}.",
             "tags": ["purchase-order", "confirmation", "delay"],
             "examples": ['{"skill":"confirm_po","poId":"PO-77810"}']},
        ],
    },
    "carrier": {
        "name": "TransAlp Logistique — carrier agent",
        "description": "Carrier agent of TransAlp Logistique. Proposes single or split delivery options, books "
                       "transport, tracks shipments and returns proofs of delivery.",
        "provider": {"organization": "TransAlp Logistique", "url": "https://transalp-logistique.example"},
        "skills": [
            {"id": "delivery_options", "name": "Delivery options",
             "description": "Propose a single delivery and, when split is allowed and goods are ready on several "
                            "dates, a split delivery. Arguments: {fromSite, toPostalCode, weightKg, parcels, "
                            "splitAllowed, readyDates}.",
             "tags": ["transport", "delivery", "options", "split"],
             "examples": ['{"skill":"delivery_options","fromSite":"LYS","toPostalCode":"69800","weightKg":120,'
                          '"parcels":6,"splitAllowed":true,"readyDates":["2026-12-17","2026-12-18"]}']},
            {"id": "book", "name": "Book transport",
             "description": "Book a delivery option for an order; idempotent on clientReference. "
                            "Arguments: {optionId, requestId, orderId, clientReference}.",
             "tags": ["transport", "booking"],
             "examples": ['{"skill":"book","optionId":"OPT-1A2B3C4D","orderId":"4600",'
                          '"clientReference":"REQ-2026-000123-book","requestId":"REQ-2026-000123"}']},
            {"id": "track", "name": "Track shipment",
             "description": "Return status, ETA and events of the shipments of an order or a tracking number. "
                            "Arguments: {orderId?, trackingNumber?}.",
             "tags": ["tracking", "eta", "status"],
             "examples": ['{"skill":"track","orderId":"4471"}', '{"skill":"track","trackingNumber":"TA-88213457"}']},
            {"id": "proof_of_delivery", "name": "Proof of delivery",
             "description": "Return delivery time, signatory and reservation noted on delivery. Arguments: {orderId}.",
             "tags": ["proof-of-delivery", "claim", "evidence"],
             "examples": ['{"skill":"proof_of_delivery","orderId":"4390"}']},
        ],
    },
}


def agent_card(system: str, base_url: str) -> dict:
    meta = AGENTS[system]
    url = f"{base_url.rstrip('/')}/{system}/a2a"
    return {
        "protocolVersion": PROTOCOL_VERSION,
        "name": meta["name"],
        "description": meta["description"],
        "url": url,
        "preferredTransport": "JSONRPC",
        "additionalInterfaces": [{"url": url, "transport": "JSONRPC"}],
        "version": AGENT_VERSION,
        "provider": meta["provider"],
        "capabilities": {"streaming": False, "pushNotifications": False, "stateTransitionHistory": False},
        "securitySchemes": {
            "bearer": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT",
                       "description": "Microsoft Entra ID bearer token (not enforced in the demonstrator)."},
        },
        "security": [{"bearer": []}],
        "defaultInputModes": ["application/json"],
        "defaultOutputModes": ["application/json"],
        "skills": [{**s, "inputModes": ["application/json"], "outputModes": ["application/json"]}
                   for s in meta["skills"]],
        "supportsAuthenticatedExtendedCard": False,
    }


class RpcError(Exception):
    def __init__(self, code: int, message: str, data: dict | None = None, http_status: int = 200):
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data
        self.http_status = http_status


class _Part(BaseModel):
    model_config = ConfigDict(extra="allow")
    kind: str


class _Message(BaseModel):
    model_config = ConfigDict(extra="allow")
    role: str = Field(pattern=r"^user$")
    messageId: str | None = Field(default=None, max_length=200)
    contextId: str | None = Field(default=None, max_length=200)
    parts: list[_Part] = Field(min_length=1, max_length=20)
    metadata: dict | None = None


class _SendParams(BaseModel):
    model_config = ConfigDict(extra="allow")
    message: _Message


class _TaskQuery(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str = Field(min_length=1, max_length=200)


def business_to_rpc(err: BusinessError) -> RpcError:
    if err.code == "invalid":
        return RpcError(INVALID_PARAMS, err.message, {"code": "invalid"})
    status = 503 if err.code == "unavailable" else 200
    return RpcError(BUSINESS_ERROR, err.message, {"code": err.code}, http_status=status)


def _envelope(rpc_id: Any, *, result: Any = None, error: RpcError | None = None) -> dict:
    if error is not None:
        body: dict[str, Any] = {"code": error.code, "message": error.message}
        if error.data is not None:
            body["data"] = error.data
        return {"jsonrpc": "2.0", "id": rpc_id, "error": body}
    return {"jsonrpc": "2.0", "id": rpc_id, "result": result}


Invoker = Callable[[str, str, dict], Awaitable[dict]]


async def handle_jsonrpc(system: str, raw: bytes, store: Store, invoke: Invoker) -> tuple[int, dict]:
    """Process one JSON-RPC request and return (http_status, response body)."""
    try:
        request = json.loads(raw or b"")
    except (ValueError, UnicodeDecodeError):
        return 200, _envelope(None, error=RpcError(PARSE_ERROR, "Parse error"))
    if not isinstance(request, dict):
        return 200, _envelope(None, error=RpcError(INVALID_REQUEST, "Invalid Request: a single JSON-RPC object is expected"))
    rpc_id = request.get("id")
    if (request.get("jsonrpc") != "2.0" or not isinstance(request.get("method"), str)
            or not isinstance(rpc_id, (str, int, type(None))) or isinstance(rpc_id, bool)):
        return 200, _envelope(None if isinstance(rpc_id, (dict, list, bool)) else rpc_id,
                              error=RpcError(INVALID_REQUEST, "Invalid Request"))
    method = request["method"]
    params = request.get("params")
    try:
        if method == "message/send":
            result = await _message_send(system, params, store, invoke)
        elif method == "tasks/get":
            result = _tasks_get(system, params, store)
        else:
            raise RpcError(METHOD_NOT_FOUND, f"Method not found: {method}")
    except RpcError as err:
        return err.http_status, _envelope(rpc_id, error=err)
    except BusinessError as err:
        rpc = business_to_rpc(err)
        return rpc.http_status, _envelope(rpc_id, error=rpc)
    return 200, _envelope(rpc_id, result=result)


async def _message_send(system: str, params: Any, store: Store, invoke: Invoker) -> dict:
    try:
        send = _SendParams.model_validate(params)
    except ValidationError as exc:
        raise RpcError(INVALID_PARAMS, f"Invalid params: {_summary(exc)}", {"code": "invalid"}) from None
    message = send.message
    data_part = None
    for part in message.parts:
        payload = (part.model_extra or {}).get("data")
        if part.kind == "data" and isinstance(payload, dict):
            data_part = payload
            if "skill" in payload:
                break
    if data_part is None:
        raise RpcError(INVALID_PARAMS, "Invalid params: a DataPart with the skill arguments is required",
                       {"code": "invalid"})
    skill = data_part.get("skill") or (message.metadata or {}).get("skill")
    skill_ids = {s["id"] for s in AGENTS[system]["skills"]}
    if not isinstance(skill, str) or skill not in skill_ids:
        raise RpcError(INVALID_PARAMS, f"Invalid params: unknown skill {skill!r}; expected one of {sorted(skill_ids)}",
                       {"code": "invalid"})
    args = {k: v for k, v in data_part.items() if k != "skill"}
    data = await invoke(system, skill, args)

    context_id = message.contextId or f"ctx-{uuid.uuid4()}"
    response = {
        "kind": "message",
        "role": "agent",
        "messageId": f"msg-{uuid.uuid4()}",
        "contextId": context_id,
        "parts": [{"kind": "data", "data": data}],
    }
    task = {
        "kind": "task",
        "id": response["messageId"],
        "contextId": context_id,
        "status": {"state": "completed", "timestamp": utc_now_iso()},
        "artifacts": [{"artifactId": f"art-{uuid.uuid4()}", "name": skill, "parts": [{"kind": "data", "data": data}]}],
        "history": [message.model_dump(exclude_none=True), response],
        "metadata": {"system": system, "skill": skill},
    }
    with store.lock:
        store.tasks[response["messageId"]] = task
        if message.messageId:
            store.tasks[message.messageId] = task
        while len(store.tasks) > MAX_TASKS:
            store.tasks.pop(next(iter(store.tasks)))
    return response


def _tasks_get(system: str, params: Any, store: Store) -> dict:
    try:
        query = _TaskQuery.model_validate(params)
    except ValidationError as exc:
        raise RpcError(INVALID_PARAMS, f"Invalid params: {_summary(exc)}", {"code": "invalid"}) from None
    task = store.tasks.get(query.id)
    if task is None or task["metadata"]["system"] != system:
        raise RpcError(TASK_NOT_FOUND, f"Task not found: {query.id}", {"code": "not_found"})
    return task


def _summary(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(p) for p in e['loc']) or 'params'}: {e['msg']}" for e in exc.errors()[:5])
