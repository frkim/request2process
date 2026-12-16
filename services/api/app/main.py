"""Request2Process control tower API (FastAPI, port 8000)."""
from __future__ import annotations

import asyncio
import contextlib
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import alerts, capabilities, config, estate_link, history, kpis, traffic
from .bus import bus
from .foundry import foundry
from .routes import demo, requests as requests_routes, system
from .routes.common import ApiError, problem
from .store import store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("r2p.api")


def _telemetry() -> None:
    if not config.APPLICATIONINSIGHTS_CONNECTION_STRING:
        return
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor  # lazy import
        configure_azure_monitor(logger_name="r2p")
    except Exception as exc:  # noqa: BLE001
        log.warning("Azure Monitor OpenTelemetry not configured: %s", exc)


async def _kpi_publisher() -> None:
    last = 0.0
    while True:
        await asyncio.sleep(1.0)
        if bus.kpis_dirty and time.monotonic() - last >= 3.0 and bus.subscribers:
            bus.kpis_dirty = False
            last = time.monotonic()
            try:
                bus.publish("kpis", kpis.compute())
            except Exception:  # noqa: BLE001
                log.exception("kpi publish failed")


async def _foundry_probe() -> None:
    while True:
        try:
            await foundry.probe()
        except Exception:  # noqa: BLE001
            pass
        await asyncio.sleep(300)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    _telemetry()
    if config.SEED_HISTORY and not store.requests:
        history.seed()
    tasks: list[asyncio.Task] = []
    if config.BACKGROUND_TASKS:
        loop = asyncio.get_running_loop()
        tasks = [loop.create_task(alerts.monitor_loop()), loop.create_task(estate_link.probe_loop()),
                 loop.create_task(estate_link.forward_events("estate", config.ESTATE_URL)),
                 loop.create_task(estate_link.forward_events("partners", config.PARTNERS_URL)),
                 loop.create_task(traffic.loop()), loop.create_task(_kpi_publisher()), loop.create_task(_foundry_probe())]
    else:
        with contextlib.suppress(Exception):
            await estate_link.probe()
    try:
        yield
    finally:
        for t in tasks:
            t.cancel()
        for r in store.requests.values():
            if r._task is not None and not r._task.done():
                r._task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await capabilities.close()
        await foundry.close()


app = FastAPI(title="Request2Process control tower API", version=config.VERSION, lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["X-Correlation-Id"])


@app.middleware("http")
async def correlation(request: Request, call_next):
    cid = request.headers.get("x-correlation-id") or f"corr-{uuid.uuid4().hex[:16]}"
    response = await call_next(request)
    response.headers["X-Correlation-Id"] = cid
    return response


@app.exception_handler(ApiError)
async def api_error(_: Request, exc: ApiError):
    return problem(exc.status, exc.title, exc.detail)


@app.exception_handler(StarletteHTTPException)
async def http_error(_: Request, exc: StarletteHTTPException):
    return problem(exc.status_code, "Error", str(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    return problem(422, "Validation error", "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()[:5]))


@app.get("/health")
async def health():
    return {"status": "ok", "service": config.SERVICE, "version": config.VERSION}


app.include_router(system.router)
app.include_router(requests_routes.router)
app.include_router(demo.router)
