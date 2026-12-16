"""Capability client: estate REST capabilities, partner agents over A2A with MCP-style fallback.

Every call carries X-Correlation-Id; writes carry an Idempotency-Key derived from requestId + step + capability.
Transient failures (HTTP 5xx, timeouts) are retried with exponential backoff. Each attempt is recorded as a ToolCall.
"""
from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any, Callable, Optional

import httpx

from . import config
from .models import PartnerExchange, ToolCall
from .store import store
from .util import now_iso, sha256

_client: Optional[httpx.AsyncClient] = None
_cards: dict[str, dict] = {}

SKILL_CAPABILITY = {
    ("supplier", "quote"): "supplier.quote",
    ("supplier", "confirm_po"): "supplier.confirm_po",
    ("carrier", "delivery_options"): "carrier.options",
    ("carrier", "book"): "carrier.book",
    ("carrier", "track"): "carrier.track",
    ("carrier", "proof_of_delivery"): "carrier.pod",
}

SYSTEM_OF = {
    "party.resolve": "crm", "history.get": "crm", "contract.get": "erp", "product.search": "erp",
    "product.find_substitutes": "erp", "price.get": "erp", "credit.get": "erp", "order.search": "erp",
    "order.create": "erp", "order.cancel": "erp", "order.update": "erp", "invoice.get": "erp",
    "credit_note.propose": "erp", "purchase_order.update": "erp", "purchase_order.impact": "erp",
    "inventory.check": "wms", "sourcing.options": "wms",
    "transfer.create": "wms", "ticket.create": "itsm", "schedule.slots": "itsm", "slot.book": "itsm",
}


class CapabilityError(Exception):
    def __init__(self, code: str, message: str, *, transient: bool = False, capability: str = "", attempts: int = 1):
        super().__init__(message)
        self.code = code
        self.message = message
        self.transient = transient
        self.capability = capability
        self.attempts = attempts


def client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=3.0))
    return _client


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def reset_cards() -> None:
    _cards.clear()


def idempotency_key(request_id: str, step_name: str, capability: str, suffix: str = "") -> str:
    return "idem-" + sha256(f"{request_id}|{step_name}|{capability}|{suffix}")[:32]


def _backoff(attempt: int) -> float:
    speed = max(0.1, store.settings.demo_speed)
    return max(0.05, 0.6 * (2 ** (attempt - 1)) / speed)


def _summarise(capability: str, data: dict) -> str:
    try:
        if capability == "party.resolve":
            return f"{data.get('partyId')} {data.get('name')} ({data.get('type')}, verified)"
        if capability == "product.search":
            items = data.get("items") or []
            return f"{len(items)} match(es)" + (f", best {items[0].get('sku')}" if items else "")
        if capability == "inventory.check":
            lines = data.get("lines") or []
            short = [l for l in lines if (l.get("shortfall") or 0) > 0]
            return f"{len(lines)} line(s) checked, {len(short)} shortfall(s)"
        if capability == "price.get":
            return f"{len(data.get('prices') or [])} contract price(s)"
        if capability == "credit.get":
            return f"available {data.get('available')} {data.get('currency', 'EUR')}, status {data.get('status')}"
        if capability in ("order.create", "order.update", "order.cancel"):
            return f"order {data.get('orderId')} {data.get('status')}" + (" (replayed)" if data.get("replayed") else "")
        if capability == "order.search":
            return f"{len(data.get('orders') or [])} order(s)"
        if capability == "transfer.create":
            return f"transfer {data.get('transferId')} eta {data.get('eta')}" + (" (replayed)" if data.get("replayed") else "")
        if capability == "sourcing.options":
            return f"{len(data.get('options') or [])} sourcing option(s)"
        if capability in ("supplier.quote",):
            return f"quote {data.get('quoteId')} {data.get('quantity')} @ {data.get('unitPrice')} on {data.get('deliveryDate')}"
        if capability == "carrier.options":
            return f"{len(data.get('options') or [])} delivery option(s)"
        if capability == "carrier.book":
            return f"booking {data.get('bookingId')}" + (" (replayed)" if data.get("replayed") else "")
        if capability == "carrier.track":
            sh = data.get("shipments") or []
            return f"{len(sh)} shipment(s)" + (f", {sh[0].get('status')} eta {sh[0].get('eta')}" if sh else "")
    except Exception:  # noqa: BLE001
        pass
    keys = ", ".join(list(data.keys())[:4]) if isinstance(data, dict) else ""
    return f"ok ({keys})"


async def call(req, step, capability: str, args: dict, *, write: bool = False, key_suffix: str = "",
               target: str = "estate", route: str = "rest", max_attempts: Optional[int] = None,
               summarise: Optional[Callable[[dict], str]] = None) -> dict:
    """Call a capability endpoint, recording ToolCalls on the step. Raises CapabilityError."""
    base = config.ESTATE_URL if target == "estate" else config.PARTNERS_URL
    url = f"{base}/capabilities/{capability}"
    correlation = getattr(req, "correlation_id", None) or f"corr-{uuid.uuid4().hex[:12]}"
    headers = {"X-Correlation-Id": correlation}
    if write:
        rid = getattr(req, "request_id", "none")
        headers["Idempotency-Key"] = idempotency_key(rid, step.name if step else "none", capability, key_suffix)
    attempts = max_attempts or (3 if write else 2)
    system = SYSTEM_OF.get(capability, target)
    last_error: Optional[CapabilityError] = None
    for attempt in range(1, attempts + 1):
        t0 = time.perf_counter()
        at = now_iso()
        try:
            resp = await client().post(url, json=args, headers=headers)
            ms = int((time.perf_counter() - t0) * 1000)
            payload: Any
            try:
                payload = resp.json()
            except ValueError:
                payload = {}
            if resp.status_code >= 500:
                err = (payload or {}).get("error") or {}
                last_error = CapabilityError(err.get("code", "unavailable"),
                                             err.get("message") or f"HTTP {resp.status_code}", transient=True,
                                             capability=capability, attempts=attempt)
            elif resp.status_code >= 400 and not isinstance(payload, dict):
                last_error = CapabilityError("invalid", f"HTTP {resp.status_code}", capability=capability)
            elif isinstance(payload, dict) and payload.get("ok") is True:
                data = payload.get("data") or {}
                if step is not None:
                    step.tool_calls.append(ToolCall(capability=capability, route=route, target=payload.get("system") or system,
                                                    at=at, duration_ms=ms, ok=True,
                                                    summary=(summarise(data) if summarise else _summarise(capability, data))))
                    step.attempts = max(step.attempts, attempt)
                return data
            else:
                err = (payload or {}).get("error") or {}
                code = err.get("code", "invalid")
                if step is not None:
                    step.tool_calls.append(ToolCall(capability=capability, route=route, target=system, at=at,
                                                    duration_ms=ms, ok=False,
                                                    summary=f"{code}: {err.get('message', '')}"[:200]))
                raise CapabilityError(code, err.get("message") or code, transient=(code == "unavailable"),
                                      capability=capability, attempts=attempt)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            ms = int((time.perf_counter() - t0) * 1000)
            last_error = CapabilityError("unavailable", f"{type(exc).__name__}: {exc}"[:200] or "timeout",
                                         transient=True, capability=capability, attempts=attempt)
        # transient failure path
        if step is not None:
            step.tool_calls.append(ToolCall(capability=capability, route=route, target=system, at=at, duration_ms=ms,
                                            ok=False, summary=f"{last_error.code}: {last_error.message} (attempt {attempt}/{attempts})"[:200]))
            step.attempts = max(step.attempts, attempt)
        if attempt < attempts:
            await asyncio.sleep(_backoff(attempt))
    assert last_error is not None
    last_error.attempts = attempts
    raise last_error


async def agent_card(partner: str) -> Optional[dict]:
    if partner in _cards:
        return _cards[partner]
    try:
        resp = await client().get(f"{config.PARTNERS_URL}/{partner}/.well-known/agent-card.json", timeout=4.0)
        if resp.status_code == 200:
            _cards[partner] = resp.json()
            return _cards[partner]
    except (httpx.HTTPError, ValueError):
        return None
    return None


def _card_has_skill(card: dict, skill: str) -> bool:
    skills = card.get("skills") or []
    if not skills:
        return True
    return any((s.get("id") == skill or s.get("name") == skill) for s in skills if isinstance(s, dict))


def _extract_a2a_data(result: Any) -> Optional[dict]:
    if not isinstance(result, dict):
        return None
    candidates = []
    candidates.extend(result.get("parts") or [])
    status = result.get("status") or {}
    if isinstance(status, dict) and isinstance(status.get("message"), dict):
        candidates.extend(status["message"].get("parts") or [])
    for art in result.get("artifacts") or []:
        candidates.extend((art or {}).get("parts") or [])
    for part in candidates:
        if isinstance(part, dict) and (part.get("kind") == "data" or part.get("type") == "data") and isinstance(part.get("data"), dict):
            return part["data"]
    return None


async def _a2a(req, step, partner: str, skill: str, args: dict, *, write: bool, key_suffix: str) -> dict:
    card = await agent_card(partner)
    capability = SKILL_CAPABILITY[(partner, skill)]
    if card is None:
        raise CapabilityError("unavailable", "agent card not reachable", transient=True, capability=capability)
    if not _card_has_skill(card, skill):
        raise CapabilityError("unavailable", f"skill {skill} not advertised", transient=True, capability=capability)
    endpoint = f"{config.PARTNERS_URL}/{partner}/a2a"
    correlation = getattr(req, "correlation_id", None) or f"corr-{uuid.uuid4().hex[:12]}"
    headers = {"X-Correlation-Id": correlation}
    if write:
        headers["Idempotency-Key"] = idempotency_key(req.request_id, step.name, capability, key_suffix)
    data = {"skill": skill, **args}
    if req is not None and "requestId" not in data:
        data["requestId"] = req.request_id
    rpc_id = uuid.uuid4().hex[:8]
    payload = {"jsonrpc": "2.0", "id": rpc_id, "method": "message/send",
               "params": {"message": {"role": "user", "messageId": f"m-{uuid.uuid4().hex[:10]}",
                                      "parts": [{"kind": "data", "data": data}]}}}
    attempts = 3 if write else 2
    last: Optional[CapabilityError] = None
    for attempt in range(1, attempts + 1):
        t0 = time.perf_counter()
        at = now_iso()
        try:
            resp = await client().post(endpoint, json=payload, headers=headers)
            ms = int((time.perf_counter() - t0) * 1000)
            body = resp.json() if resp.content else {}
            if resp.status_code >= 500:
                last = CapabilityError("unavailable", f"HTTP {resp.status_code}", transient=True, capability=capability)
            elif isinstance(body, dict) and body.get("error"):
                err = body["error"]
                code = ((err.get("data") or {}).get("code")) or "invalid"
                step.tool_calls.append(ToolCall(capability=f"{partner}.{skill}", route="a2a", target=partner, at=at,
                                                duration_ms=ms, ok=False, summary=f"{code}: {err.get('message', '')}"[:200]))
                raise CapabilityError(code, err.get("message", code), transient=(code == "unavailable"), capability=capability)
            else:
                result = _extract_a2a_data((body or {}).get("result"))
                if result is None:
                    last = CapabilityError("invalid", "no data part in A2A response", transient=True, capability=capability)
                else:
                    step.tool_calls.append(ToolCall(capability=f"{partner}.{skill}", route="a2a", target=partner, at=at,
                                                    duration_ms=ms, ok=True, summary=_summarise(capability, result)))
                    step.attempts = max(step.attempts, attempt)
                    return result
        except (httpx.TimeoutException, httpx.TransportError, ValueError) as exc:
            ms = int((time.perf_counter() - t0) * 1000)
            last = CapabilityError("unavailable", f"{type(exc).__name__}", transient=True, capability=capability)
        step.tool_calls.append(ToolCall(capability=f"{partner}.{skill}", route="a2a", target=partner, at=at,
                                        duration_ms=ms, ok=False, summary=f"{last.code}: {last.message} (attempt {attempt}/{attempts})"))
        if attempt < attempts:
            await asyncio.sleep(_backoff(attempt))
    assert last is not None
    raise last


async def partner(req, step, partner_name: str, skill: str, args: dict, *, write: bool = False, key_suffix: str = "",
                  accepted_terms: Optional[str] = None, within_policy: bool = True) -> tuple[dict, PartnerExchange]:
    """Call a partner agent over A2A (when enabled), falling back to the MCP-style capability route."""
    capability = SKILL_CAPABILITY[(partner_name, skill)]
    route = "mcp"
    data: Optional[dict] = None
    if store.settings.a2a_enabled:
        try:
            data = await _a2a(req, step, partner_name, skill, args, write=write, key_suffix=key_suffix)
            route = "a2a"
        except CapabilityError as exc:
            if not exc.transient:
                raise
            data = None
    if data is None:
        data = await call(req, step, capability, args, write=write, key_suffix=key_suffix, target="partners", route="mcp")
    exchange = PartnerExchange(partner=partner_name, capability=capability, route=route, request=args, response=data,
                               accepted_terms=accepted_terms, within_policy=within_policy)
    if req is not None:
        req.partner_exchanges.append(exchange)
    return data, exchange


async def get_json(url: str, timeout: float = 5.0) -> Any:
    resp = await client().get(url, timeout=timeout, headers={"X-Correlation-Id": f"corr-{uuid.uuid4().hex[:12]}"})
    resp.raise_for_status()
    return resp.json()


async def post_json(url: str, body: dict, timeout: float = 10.0) -> Any:
    resp = await client().post(url, json=body, timeout=timeout, headers={"X-Correlation-Id": f"corr-{uuid.uuid4().hex[:12]}"})
    try:
        return resp.json()
    except ValueError:
        return {"ok": resp.status_code < 400}
