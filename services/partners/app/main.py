"""Request2Process partner agents: simulated supplier (Voltis Industrie) and carrier (TransAlp Logistique)."""

from __future__ import annotations

import asyncio
import logging
import os
import time
import uuid
from typing import Any, Literal

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field, ValidationError

from . import a2a, carrier, supplier
from .events import bus
from .store import SYSTEMS, BusinessError, Store

SERVICE = "partners"
VERSION = "1.0.0"
logger = logging.getLogger("partners")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def _configure_telemetry() -> None:
    if not os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING"):
        return
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor

        configure_azure_monitor(logger_name="partners")
    except Exception as exc:  # telemetry must never prevent the service from starting
        logger.warning("Azure Monitor OpenTelemetry not configured: %s", exc)


_configure_telemetry()

store = Store(publish=bus.publish)

# (system, skill) -> (argument model, implementation); shared by the A2A and MCP-style routes.
SKILLS: dict[tuple[str, str], tuple[type[BaseModel], Any]] = {
    ("supplier", "quote"): (supplier.QuoteArgs, supplier.quote),
    ("supplier", "confirm_po"): (supplier.ConfirmPoArgs, supplier.confirm_po),
    ("carrier", "delivery_options"): (carrier.DeliveryOptionsArgs, carrier.delivery_options),
    ("carrier", "book"): (carrier.BookArgs, carrier.book),
    ("carrier", "track"): (carrier.TrackArgs, carrier.track),
    ("carrier", "proof_of_delivery"): (carrier.PodArgs, carrier.proof_of_delivery),
}
CAPABILITIES: dict[str, tuple[str, str]] = {
    "supplier.quote": ("supplier", "quote"),
    "supplier.confirm_po": ("supplier", "confirm_po"),
    "carrier.options": ("carrier", "delivery_options"),
    "carrier.book": ("carrier", "book"),
    "carrier.track": ("carrier", "track"),
    "carrier.pod": ("carrier", "proof_of_delivery"),
}

SCREENS = [
    {"system": "supplier", "label": "Supplier agent — Voltis Industrie", "collections": ["quotes", "confirmations"]},
    {"system": "carrier", "label": "Carrier agent — TransAlp Logistique", "collections": ["bookings", "shipments"]},
]
COLUMNS: dict[tuple[str, str], list[tuple[str, str]]] = {
    ("supplier", "quotes"): [("quoteId", "Quote"), ("sku", "SKU"), ("quantity", "Quantity"),
                             ("unitPrice", "Unit price"), ("currency", "Currency"), ("totalAmount", "Amount"),
                             ("deliverTo", "Deliver to"), ("deliveryDate", "Delivery date"),
                             ("leadTimeDays", "Lead time (days)"), ("validUntil", "Valid until"),
                             ("requestId", "Request")],
    ("supplier", "confirmations"): [("poId", "Purchase order"), ("sku", "SKU"), ("quantity", "Quantity"),
                                    ("originalDate", "Original date"), ("confirmedDate", "Confirmed date"),
                                    ("delayDays", "Delay (days)"), ("status", "Status"), ("reason", "Reason")],
    ("carrier", "bookings"): [("bookingId", "Booking"), ("orderId", "Order"), ("optionId", "Option"),
                              ("mode", "Mode"), ("trackingNumbers", "Tracking numbers"), ("totalCost", "Cost"),
                              ("currency", "Currency"), ("clientReference", "Client reference"),
                              ("status", "Status")],
    ("carrier", "shipments"): [("trackingNumber", "Tracking number"), ("orderId", "Order"), ("status", "Status"),
                               ("eta", "ETA"), ("fromSite", "From"), ("toPostalCode", "To postal code"),
                               ("lastLocation", "Last location"), ("deliveredAt", "Delivered at"),
                               ("signedBy", "Signed by"), ("reservation", "Reservation")],
}


async def invoke(system: str, skill: str, args: dict) -> dict:
    """Single execution path for both routes: failure injection, latency, validation, business logic."""
    if store.failures.get(system):
        raise BusinessError("unavailable", f"The {system} agent is temporarily unavailable")
    if store.latency_ms > 0:
        await asyncio.sleep(store.latency_ms / 1000)
    model, implementation = SKILLS[(system, skill)]
    try:
        parsed = model.model_validate(args)
    except ValidationError as exc:
        details = "; ".join(f"{'.'.join(str(p) for p in e['loc']) or 'arguments'}: {e['msg']}"
                            for e in exc.errors()[:5])
        raise BusinessError("invalid", f"Invalid arguments for {skill}: {details}") from None
    return implementation(store, parsed)


class CorrelationIdMiddleware:
    """Echo (or create) X-Correlation-Id on every response and log it."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        correlation_id = headers.get("x-correlation-id", "")[:128] or str(uuid.uuid4())
        scope.setdefault("state", {})["correlation_id"] = correlation_id

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                message.setdefault("headers", [])
                message["headers"] = [h for h in message["headers"] if h[0].lower() != b"x-correlation-id"]
                message["headers"].append((b"x-correlation-id", correlation_id.encode("latin-1", "replace")))
                logger.info("%s %s -> %s correlationId=%s", scope["method"], scope["path"],
                            message["status"], correlation_id)
            await send(message)

        await self.app(scope, receive, send_wrapper)


app = FastAPI(title="Request2Process partner agents", version=VERSION)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["X-Correlation-Id"])
app.add_middleware(CorrelationIdMiddleware)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


# ------------------------------------------------------------------------- A2A
@app.get("/supplier/.well-known/agent-card.json")
async def supplier_card(request: Request) -> dict:
    return a2a.agent_card("supplier", str(request.base_url))


@app.get("/carrier/.well-known/agent-card.json")
async def carrier_card(request: Request) -> dict:
    return a2a.agent_card("carrier", str(request.base_url))


async def _a2a(system: str, request: Request) -> JSONResponse:
    status, body = await a2a.handle_jsonrpc(system, await request.body(), store, invoke)
    return JSONResponse(body, status_code=status)


@app.post("/supplier/a2a")
async def supplier_a2a(request: Request) -> JSONResponse:
    return await _a2a("supplier", request)


@app.post("/carrier/a2a")
async def carrier_a2a(request: Request) -> JSONResponse:
    return await _a2a("carrier", request)


# --------------------------------------------------------- MCP-style fallback
@app.post("/capabilities/{capability}")
async def capability(capability: str, request: Request) -> JSONResponse:
    started = time.perf_counter()
    target = CAPABILITIES.get(capability)
    if target is None:
        return JSONResponse({"ok": False, "error": {"code": "not_found",
                                                    "message": f"Unknown capability {capability}"}}, status_code=404)
    system, skill = target

    def envelope(payload: dict, status: int = 200) -> JSONResponse:
        payload.update(system=system, latencyMs=int((time.perf_counter() - started) * 1000))
        return JSONResponse(payload, status_code=status)

    try:
        args = await request.json()
    except ValueError:
        args = None
    if not isinstance(args, dict):
        if store.failures.get(system):
            return envelope({"ok": False, "error": {"code": "unavailable",
                                                    "message": f"The {system} agent is temporarily unavailable"}}, 503)
        return envelope({"ok": False, "error": {"code": "invalid", "message": "A JSON object of arguments is required"}})
    idempotency_key = request.headers.get("idempotency-key")
    if skill == "book" and idempotency_key and not args.get("clientReference"):
        args = {**args, "clientReference": idempotency_key[:120]}
    try:
        data = await invoke(system, skill, args)
    except BusinessError as err:
        status = 503 if err.code == "unavailable" else 200
        return envelope({"ok": False, "error": {"code": err.code, "message": err.message}}, status)
    return envelope({"ok": True, "data": data})


# --------------------------------------------------------------------- screens
@app.get("/systems")
async def systems() -> list[dict]:
    return SCREENS


@app.get("/systems/{system}/{collection}")
async def system_collection(system: str, collection: str, limit: int = Query(200, ge=1, le=1000)) -> JSONResponse:
    key = (system, collection)
    if key not in COLUMNS:
        return JSONResponse({"type": "about:blank", "title": "Not Found", "status": 404,
                             "detail": f"Unknown collection {system}/{collection}"}, status_code=404)
    return JSONResponse({
        "columns": [{"key": k, "label": label} for k, label in COLUMNS[key]],
        "items": store.list_items(system, collection, limit),
    })


@app.get("/events")
async def events() -> StreamingResponse:
    return StreamingResponse(bus.stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no",
                                      "Connection": "keep-alive"})


# ---------------------------------------------------------------------- admin
class LatencyBody(BaseModel):
    ms: int = Field(ge=0, le=60000)


class FailureBody(BaseModel):
    system: Literal["supplier", "carrier"]
    enabled: bool


@app.post("/admin/reset")
async def admin_reset() -> dict:
    started = time.perf_counter()
    store.reset()
    return {"ok": True, "durationMs": int((time.perf_counter() - started) * 1000)}


@app.post("/admin/latency")
async def admin_latency(body: LatencyBody) -> dict:
    store.latency_ms = body.ms
    return {"ok": True, "latencyMs": store.latency_ms}


@app.post("/admin/failure")
async def admin_failure(body: FailureBody) -> dict:
    store.failures[body.system] = body.enabled
    return {"ok": True, "failures": dict(store.failures)}


@app.get("/admin/state")
async def admin_state() -> dict:
    return {"latencyMs": store.latency_ms, "failures": {s: store.failures[s] for s in SYSTEMS},
            "counts": store.counts(), "today": store.today.isoformat()}
