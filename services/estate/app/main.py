"""Simulated third-party estate (ERP, CRM, WMS, ITSM) for the Request2Process demonstrator."""

from __future__ import annotations

import contextlib
import contextvars
import logging
import os
import uuid
from typing import Any, AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.routing import Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from . import screens
from .capabilities import CAPABILITIES, execute, runtime
from .events import bus, sse_stream
from .mcp_server import MCP_PATH, mcp_endpoint
from .store import SYSTEMS, public

VERSION = "1.0.0"
correlation_var: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="-")


class _CorrelationFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = correlation_var.get()
        return True


def _configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.addFilter(_CorrelationFilter())
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s [cid=%(correlation_id)s] %(message)s"))
    root = logging.getLogger("estate")
    if not root.handlers:
        root.addHandler(handler)
        root.setLevel(logging.INFO)
        root.propagate = False


def _configure_telemetry() -> None:
    if not os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING"):
        return
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor  # type: ignore[import-not-found]

        configure_azure_monitor(logger_name="estate")
        logging.getLogger("estate").info("Azure Monitor OpenTelemetry enabled")
    except Exception as exc:  # noqa: BLE001 - telemetry is optional
        logging.getLogger("estate").warning("OpenTelemetry not enabled: %s", exc)


class CorrelationMiddleware:
    """Reads or creates X-Correlation-Id and echoes it on every response (pure ASGI, SSE-safe)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        cid = headers.get("x-correlation-id") or f"est-{uuid.uuid4()}"
        token = correlation_var.set(cid)
        scope.setdefault("state", {})["correlation_id"] = cid

        async def send_with_header(message: Message) -> None:
            if message["type"] == "http.response.start":
                message.setdefault("headers", [])
                message["headers"] = [h for h in message["headers"] if h[0].lower() != b"x-correlation-id"]
                message["headers"].append((b"x-correlation-id", cid.encode("latin-1")))
            await send(message)

        try:
            await self.app(scope, receive, send_with_header)
        finally:
            correlation_var.reset(token)


_configure_logging()
_configure_telemetry()
log = logging.getLogger("estate.main")


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    async with mcp_endpoint.lifespan():
        log.info("estate started (today=%s, %d capabilities, MCP at %s)", runtime.store.today,
                 len(CAPABILITIES), MCP_PATH)
        yield


app = FastAPI(title="Request2Process simulated estate", version=VERSION, lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["X-Correlation-Id"])
app.add_middleware(CorrelationMiddleware)
app.router.routes.append(Route(MCP_PATH, endpoint=mcp_endpoint))
app.router.routes.append(Route(MCP_PATH + "/", endpoint=mcp_endpoint))


def _err(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"ok": False, "error": {"code": code, "message": message}}, status_code=status)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "estate", "version": VERSION}


@app.post("/capabilities/{capability}")
async def capability(capability: str, request: Request) -> JSONResponse:
    raw = await request.body()
    args: Any = {}
    if raw.strip():
        try:
            args = await request.json()
        except ValueError:
            return _err(400, "invalid", "Request body must be valid JSON")
    status, body = await execute(capability, args, request.headers.get("idempotency-key"), correlation_var.get())
    return JSONResponse(body, status_code=status)


@app.get("/capabilities")
async def list_capabilities() -> dict[str, Any]:
    return {"items": [{"name": c.name, "system": c.system, "write": c.write} for c in CAPABILITIES.values()]}


@app.get("/catalog/skus")
async def catalog_skus() -> dict[str, Any]:
    products = sorted(runtime.store.coll("erp", "products").values(), key=lambda p: p["sku"])
    return {"items": [{k: p[k] for k in ("sku", "description", "unit", "packSize", "listPrice", "status",
                                         "brand", "category", "ean", "successorSku", "weightKg")} for p in products]}


@app.get("/systems")
async def get_systems() -> list[dict[str, Any]]:
    return screens.systems()


@app.get("/systems/{system}/{collection}")
async def get_screen(system: str, collection: str, limit: int = 200) -> JSONResponse:
    data = screens.screen(runtime.store, system, collection, limit)
    if data is None:
        return _err(404, "not_found", f"Unknown collection {system}/{collection}")
    return JSONResponse(data)


@app.get("/systems/{system}/{collection}/{record_id}")
async def get_record(system: str, collection: str, record_id: str) -> JSONResponse:
    if system not in runtime.store.data or collection not in runtime.store.data[system]:
        return _err(404, "not_found", f"Unknown collection {system}/{collection}")
    record = runtime.store.get(system, collection, record_id)
    if record is None:
        return _err(404, "not_found", f"Record {record_id} not found")
    return JSONResponse({**public(record), "_id": record["_id"], "_updatedAt": record["_updatedAt"],
                         "_createdByAgent": record["_createdByAgent"]})


@app.get("/events")
async def events(request: Request) -> StreamingResponse:
    return StreamingResponse(
        sse_stream(bus, request.is_disconnected),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


@app.post("/admin/reset")
async def admin_reset() -> dict[str, Any]:
    duration = runtime.reset()
    bus.publish("estate.reset", {"at": runtime.store.today.isoformat(), "durationMs": duration})
    log.info("estate reset in %d ms", duration)
    return {"ok": True, "durationMs": duration}


@app.post("/admin/latency")
async def admin_latency(request: Request) -> JSONResponse:
    try:
        body = await request.json()
        ms = int(body.get("ms", 0))
    except (ValueError, TypeError, AttributeError):
        return _err(400, "invalid", "Body must be {\"ms\": <non-negative integer>}")
    if ms < 0 or ms > 60000:
        return _err(400, "invalid", "'ms' must be between 0 and 60000")
    runtime.latency_ms = ms
    return JSONResponse({"ok": True, "latencyMs": ms})


@app.post("/admin/failure")
async def admin_failure(request: Request) -> JSONResponse:
    try:
        body = await request.json()
        system = str(body.get("system", "")).lower()
        enabled = bool(body.get("enabled"))
    except (ValueError, TypeError, AttributeError):
        return _err(400, "invalid", "Body must be {\"system\": ..., \"enabled\": bool}")
    if system not in SYSTEMS:
        return _err(400, "invalid", f"'system' must be one of {', '.join(SYSTEMS)}")
    runtime.failures[system] = enabled
    log.warning("failure injection %s=%s", system, enabled)
    return JSONResponse({"ok": True, "failures": dict(runtime.failures)})


@app.get("/admin/state")
async def admin_state() -> dict[str, Any]:
    return runtime.state()
