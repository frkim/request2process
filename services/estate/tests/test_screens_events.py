from __future__ import annotations

import json
import threading
import time

import httpx

from app.capabilities import runtime
from app.store import COLLECTIONS


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "service": "estate", "version": "1.0.0"}


def test_catalog(client):
    items = client.get("/catalog/skus").json()["items"]
    assert len(items) == len(runtime.store.coll("erp", "products"))
    dj = next(i for i in items if i["sku"] == "VLT-DJ16-1P")
    assert {k: dj[k] for k in ("description", "unit", "packSize", "listPrice", "status")} == {
        "description": "Disjoncteur modulaire 1P+N 16A courbe C 6kA", "unit": "PCE", "packSize": 12,
        "listPrice": 9.80, "status": "active"}


def test_systems_and_screens(client):
    systems = client.get("/systems").json()
    assert [s["system"] for s in systems] == ["erp", "crm", "wms", "itsm"]
    assert systems[0]["label"] == "ERP (SAP-style)"
    assert systems[0]["collections"] == ["customers", "products", "orders", "invoices", "credit-notes", "purchase-orders"]
    for system, collections in COLLECTIONS.items():
        for collection in collections:
            body = client.get(f"/systems/{system}/{collection}?limit=200").json()
            assert 1 <= len(body["columns"]) <= 9
            assert body["items"], (system, collection)
            for item in body["items"]:
                assert {"_id", "_updatedAt", "_createdByAgent"} <= set(item)
            stamps = [i["_updatedAt"] for i in body["items"]]
            assert stamps == sorted(stamps, reverse=True)
    orders = client.get("/systems/erp/orders?limit=5").json()
    assert [c["key"] for c in orders["columns"]] == ["VBELN", "KUNNR", "NAME1", "ERDAT", "NETWR", "WAERK", "GBSTK",
                                                     "WERKS", "LFDAT"]
    assert len(orders["items"]) == 5
    customer_keys = {c["key"] for c in client.get("/systems/erp/customers").json()["columns"]}
    assert {"KUNNR", "NAME1", "ORT01", "LAND1", "KLIMK", "SKFOR", "CRBLB"} <= customer_keys
    product_keys = {c["key"] for c in client.get("/systems/erp/products").json()["columns"]}
    assert {"MATNR", "MAKTX", "MEINS", "EAN11"} <= product_keys
    assert client.get("/systems/erp/unknown").status_code == 404


def test_new_order_on_top_of_screen(client):
    client.post("/capabilities/order.create", headers={"Idempotency-Key": "screen-1"},
                json={"partyId": "C-10021", "lines": [{"sku": "KBL-ICTA-20-100", "quantity": 2}]})
    top = client.get("/systems/erp/orders?limit=1").json()["items"][0]
    assert top["VBELN"] == "4600" and top["_createdByAgent"] is True


def test_sse_emits_estate_changed(live_server):
    received: list[dict] = []
    ready = threading.Event()

    def listen() -> None:
        with httpx.stream("GET", f"{live_server}/events", timeout=10) as response:
            assert response.headers["content-type"].startswith("text/event-stream")
            assert response.headers["cache-control"] == "no-cache"
            assert response.headers["x-accel-buffering"] == "no"
            event = None
            for line in response.iter_lines():
                if line.startswith(": connected"):
                    ready.set()
                elif line.startswith("event: "):
                    event = line[7:]
                elif line.startswith("data: ") and event == "estate.changed":
                    received.append(json.loads(line[6:]))
                    if any(r["collection"] == "tickets" for r in received):
                        return

    thread = threading.Thread(target=listen, daemon=True)
    thread.start()
    assert ready.wait(5)
    response = httpx.post(f"{live_server}/capabilities/ticket.create", headers={"Idempotency-Key": "sse-1"},
                          json={"title": "SSE test", "description": "x", "requestId": "r", "category": "it"})
    assert response.json()["ok"] is True
    thread.join(timeout=5)
    change = next(r for r in received if r["collection"] == "tickets")
    assert change["system"] == "itsm" and change["action"] == "created"
    assert change["id"] == response.json()["data"]["ticketId"] and change["at"]
    deadline = time.time() + 2
    while time.time() < deadline and runtime.state()["subscribers"]:
        time.sleep(0.05)
    runtime.reset()
