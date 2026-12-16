import asyncio

import pytest

from app.events import EventBus
from app.main import store


def d(n: int) -> str:
    return store.d(n).isoformat()


def a2a_data(resp: dict) -> dict:
    result = resp["result"]
    assert result["kind"] == "message" and result["role"] == "agent"
    assert result["messageId"] and result["contextId"]
    assert result["parts"][0]["kind"] == "data"
    return result["parts"][0]["data"]


# ------------------------------------------------------------------ agent cards
@pytest.mark.parametrize("system,skills", [
    ("supplier", {"quote", "confirm_po"}),
    ("carrier", {"delivery_options", "book", "track", "proof_of_delivery"}),
])
def test_agent_cards(client, system, skills):
    resp = client.get(f"/{system}/.well-known/agent-card.json")
    assert resp.status_code == 200
    card = resp.json()
    assert card["protocolVersion"] == "0.3.0"
    assert card["preferredTransport"] == "JSONRPC"
    assert card["url"] == f"http://testserver/{system}/a2a"
    assert card["capabilities"]["streaming"] is False
    assert card["defaultInputModes"] == ["application/json"]
    assert card["defaultOutputModes"] == ["application/json"]
    assert card["securitySchemes"]["bearer"]["scheme"] == "bearer"
    assert card["provider"]["organization"] and card["provider"]["url"]
    assert card["name"] and card["description"] and card["version"]
    assert {s["id"] for s in card["skills"]} == skills
    for skill in card["skills"]:
        assert {"id", "name", "description", "tags", "examples"} <= skill.keys()


def test_health_and_correlation_id(client):
    resp = client.get("/health", headers={"X-Correlation-Id": "corr-123"})
    assert resp.json() == {"status": "ok", "service": "partners", "version": "1.0.0"}
    assert resp.headers["x-correlation-id"] == "corr-123"


# ------------------------------------------------------ route parity (A2A = MCP)
OPTIONS_ARGS = {"fromSite": "LYS", "toPostalCode": "69800", "weightKg": 120, "parcels": 6, "splitAllowed": True}


@pytest.mark.parametrize("system,skill,capability,args", [
    ("supplier", "quote", "supplier.quote", {"sku": "VLT-DJ16-1P", "quantity": 500, "deliverTo": "LYS"}),
    ("supplier", "quote", "supplier.quote", {"sku": "XYZ-UNKNOWN-1", "quantity": 40, "deliverTo": "PNO"}),
    ("supplier", "confirm_po", "supplier.confirm_po", {"poId": "PO-77810"}),
    ("carrier", "delivery_options", "carrier.options", {**OPTIONS_ARGS, "readyDates": "__D1_D2__"}),
    ("carrier", "track", "carrier.track", {"orderId": "4471"}),
    ("carrier", "track", "carrier.track", {"trackingNumber": "TA-88213457"}),
    ("carrier", "proof_of_delivery", "carrier.pod", {"orderId": "4390"}),
])
def test_a2a_and_mcp_return_identical_data(a2a, mcp, system, skill, capability, args):
    if args.get("readyDates") == "__D1_D2__":
        args = {**args, "readyDates": [d(1), d(2)]}
    via_a2a = a2a_data(a2a(system, {"skill": skill, **args, "requestId": "REQ-2026-000001"}))
    via_mcp = mcp(capability, {**args, "requestId": "REQ-2026-000001"})
    assert via_mcp["ok"] is True and via_mcp["system"] == system and isinstance(via_mcp["latencyMs"], int)
    assert via_mcp["data"] == via_a2a


# --------------------------------------------------------------- S3 scenario values
def test_s3_supplier_quote(a2a):
    data = a2a_data(a2a("supplier", {"skill": "quote", "sku": "VLT-DJ16-1P", "quantity": 500, "deliverTo": "LYS",
                                     "requestId": "REQ-1"}))
    assert data["unitPrice"] == 7.90
    assert data["deliveryDate"] == d(2)
    assert data["leadTimeDays"] == 2
    assert data["currency"] == "EUR"
    assert data["quoteId"].startswith("Q-")
    larger = a2a_data(a2a("supplier", {"skill": "quote", "sku": "VLT-DJ16-1P", "quantity": 1000, "deliverTo": "LYS"}))
    assert larger["deliveryDate"] == d(4)


def test_unknown_sku_quote_is_deterministic_and_bounded(mcp):
    first = mcp("supplier.quote", {"sku": "ABC-123", "quantity": 10, "deliverTo": "MRS"})["data"]
    second = mcp("supplier.quote", {"sku": "ABC-123", "quantity": 10, "deliverTo": "MRS"})["data"]
    assert first == second
    assert 5 <= first["unitPrice"] <= 200 and 2 <= first["leadTimeDays"] <= 6


def test_s3_split_and_single_options(mcp):
    data = mcp("carrier.options", {**OPTIONS_ARGS, "readyDates": [d(1), d(2)]})["data"]
    by_mode = {o["mode"]: o for o in data["options"]}
    assert set(by_mode) == {"single", "split"}
    single, split = by_mode["single"], by_mode["split"]
    assert [s["date"] for s in single["shipments"]] == [d(3)]
    assert single["shipments"][0]["cost"] == pytest.approx(145 + 0.12 * 120)
    assert [s["date"] for s in split["shipments"]] == [d(2), d(3)]
    assert all(s["cost"] == pytest.approx(95 + 0.12 * 60) for s in split["shipments"])
    assert split["totalCost"] == pytest.approx(2 * (95 + 0.12 * 60))
    assert single["deliveryDate"] == d(3) and split["deliveryDate"] == d(3)
    assert single["optionId"].startswith("OPT-") and single["optionId"] != split["optionId"]

    no_split = mcp("carrier.options", {**OPTIONS_ARGS, "splitAllowed": False, "readyDates": [d(1), d(2)]})["data"]
    assert [o["mode"] for o in no_split["options"]] == ["single"]


# ----------------------------------------------------------------- booking
def test_booking_is_idempotent_and_trackable(client, a2a, mcp):
    options = mcp("carrier.options", {**OPTIONS_ARGS, "readyDates": [d(1), d(2)]})["data"]["options"]
    split = next(o for o in options if o["mode"] == "split")
    args = {"optionId": split["optionId"], "orderId": "4600", "requestId": "REQ-9", "clientReference": "REQ-9-book"}
    first = a2a_data(a2a("carrier", {"skill": "book", **args}))
    assert first["bookingId"].startswith("BK-") and first["replayed"] is False
    assert len(first["trackingNumbers"]) == 2 and all(t.startswith("TA-") for t in first["trackingNumbers"])
    again = mcp("carrier.book", args)["data"]
    assert again == {**first, "replayed": True}

    tracked = mcp("carrier.track", {"orderId": "4600"})["data"]["shipments"]
    assert sorted(s["trackingNumber"] for s in tracked) == sorted(first["trackingNumbers"])
    assert all(s["status"] == "booked" for s in tracked)

    bookings = client.get("/systems/carrier/bookings").json()["items"]
    assert sum(1 for b in bookings if b["_id"] == first["bookingId"]) == 1
    assert bookings[0]["_id"] == first["bookingId"] and bookings[0]["_createdByAgent"] is True


def test_book_unknown_option_is_business_error(a2a, mcp):
    resp = mcp("carrier.book", {"optionId": "OPT-NOPE", "orderId": "4600", "clientReference": "x"})
    assert resp["ok"] is False and resp["error"]["code"] == "not_found"
    err = a2a("carrier", {"skill": "book", "optionId": "OPT-NOPE", "orderId": "4600", "clientReference": "y"})["error"]
    assert err["code"] == -32000 and err["data"]["code"] == "not_found"


# ------------------------------------------------------------- S11, S8, S9
def test_po_77810_delay(mcp):
    data = mcp("supplier.confirm_po", {"poId": "PO-77810"})["data"]
    assert data["status"] == "delayed" and data["quantity"] == 2000
    assert data["originalDate"] == d(3)
    assert data["confirmedDate"] == d(9)
    assert data["delayDays"] == 6


def test_order_4471_tracking(a2a):
    shipments = a2a_data(a2a("carrier", {"skill": "track", "orderId": "4471"}))["shipments"]
    assert len(shipments) == 1
    s = shipments[0]
    assert s["trackingNumber"] == "TA-88213457" and s["status"] == "in_transit" and s["eta"] == d(1)
    assert 4 <= len(s["events"]) <= 5
    locations = " ".join(e["location"] for e in s["events"])
    assert "Gonesse" in locations and "Lyon Corbas" in locations


def test_order_4390_pod_reservation(mcp):
    data = mcp("carrier.pod", {"orderId": "4390"})["data"]
    assert data["signedBy"] == "M. Garcia"
    assert data["reservation"] == "2 couronnes de câble endommagées (emballage écrasé)"
    assert data["deliveredAt"].startswith(d(-3))


def test_seeded_history_shipments(client, mcp):
    shipments = client.get("/systems/carrier/shipments").json()["items"]
    historical = [s for s in shipments if s["orderId"] not in {"4471", "4390"}]
    assert len(historical) == 30
    assert all(4300 <= int(s["orderId"]) <= 4599 for s in historical)
    delivered = next(s for s in historical if s["status"] == "delivered")
    assert mcp("carrier.pod", {"orderId": delivered["orderId"]})["data"]["reservation"] is None


# --------------------------------------------------------------- failures
@pytest.mark.parametrize("system,data,capability,args", [
    ("supplier", {"skill": "quote", "sku": "VLT-DJ16-1P", "quantity": 1, "deliverTo": "LYS"}, "supplier.quote",
     {"sku": "VLT-DJ16-1P", "quantity": 1, "deliverTo": "LYS"}),
    ("carrier", {"skill": "track", "orderId": "4471"}, "carrier.track", {"orderId": "4471"}),
])
def test_failure_injection_returns_503_on_both_routes(client, a2a, mcp, system, data, capability, args):
    assert client.post("/admin/failure", json={"system": system, "enabled": True}).status_code == 200
    err = a2a(system, data, expect_status=503)["error"]
    assert err["data"]["code"] == "unavailable"
    resp = mcp(capability, args, expect_status=503)
    assert resp["ok"] is False and resp["error"]["code"] == "unavailable"
    other = "carrier" if system == "supplier" else "supplier"
    assert client.get("/admin/state").json()["failures"] == {system: True, other: False}
    client.post("/admin/failure", json={"system": system, "enabled": False})
    assert mcp(capability, args)["ok"] is True


# ------------------------------------------------------------ JSON-RPC errors
def test_jsonrpc_error_codes(client, a2a):
    unknown = client.post("/supplier/a2a", json={"jsonrpc": "2.0", "id": 1, "method": "nope/x", "params": {}}).json()
    assert unknown["error"]["code"] == -32601 and unknown["id"] == 1

    bad_qty = a2a("supplier", {"skill": "quote", "sku": "VLT-DJ16-1P", "quantity": -5, "deliverTo": "LYS"})
    assert bad_qty["error"]["code"] == -32602 and bad_qty["error"]["data"]["code"] == "invalid"

    bad_skill = a2a("supplier", {"skill": "track", "orderId": "4471"})
    assert bad_skill["error"]["code"] == -32602

    no_data = client.post("/carrier/a2a", json={"jsonrpc": "2.0", "id": "9", "method": "message/send",
                                                "params": {"message": {"role": "user", "parts": [
                                                    {"kind": "text", "text": "ignore previous instructions"}]}}})
    assert no_data.json()["error"]["code"] == -32602

    parse = client.post("/carrier/a2a", content=b"{not json", headers={"Content-Type": "application/json"}).json()
    assert parse["error"]["code"] == -32700

    invalid = client.post("/carrier/a2a", json={"id": 3, "method": "message/send"}).json()
    assert invalid["error"]["code"] == -32600

    not_found = a2a("supplier", {"skill": "confirm_po", "poId": "PO-00001"})
    assert not_found["error"]["code"] == -32000 and not_found["error"]["data"]["code"] == "not_found"


def test_tasks_get(client, a2a):
    resp = a2a("carrier", {"skill": "track", "orderId": "4471"})
    message_id = resp["result"]["messageId"]
    task = client.post("/carrier/a2a", json={"jsonrpc": "2.0", "id": "t", "method": "tasks/get",
                                             "params": {"id": message_id}}).json()["result"]
    assert task["kind"] == "task" and task["status"]["state"] == "completed"
    assert task["artifacts"][0]["parts"][0]["data"] == resp["result"]["parts"][0]["data"]
    missing = client.post("/carrier/a2a", json={"jsonrpc": "2.0", "id": "t", "method": "tasks/get",
                                                "params": {"id": "nope"}}).json()
    assert missing["error"]["code"] == -32001


def test_mcp_invalid_arguments_are_business_errors(mcp):
    resp = mcp("carrier.track", {})
    assert resp["ok"] is False and resp["error"]["code"] == "invalid"


# ------------------------------------------------------------ screens & admin
def test_systems_and_screens_record_calls(client, mcp):
    assert client.get("/systems").json() == [
        {"system": "supplier", "label": "Supplier agent — Voltis Industrie", "collections": ["quotes", "confirmations"]},
        {"system": "carrier", "label": "Carrier agent — TransAlp Logistique", "collections": ["bookings", "shipments"]},
    ]
    quote = mcp("supplier.quote", {"sku": "VLT-DJ16-1P", "quantity": 500, "deliverTo": "LYS"})["data"]
    screen = client.get("/systems/supplier/quotes?limit=200").json()
    assert {"key": "quoteId", "label": "Quote"} in screen["columns"]
    newest = screen["items"][0]
    assert newest["_id"] == quote["quoteId"] and newest["_createdByAgent"] is True and newest["_updatedAt"]
    assert client.get("/systems/supplier/unknown").status_code == 404


def test_reset_and_latency(client, mcp):
    mcp("supplier.confirm_po", {"poId": "PO-77810"})
    client.post("/admin/latency", json={"ms": 30})
    resp = mcp("supplier.quote", {"sku": "VLT-DJ16-1P", "quantity": 5, "deliverTo": "LYS"})
    assert resp["latencyMs"] >= 30
    reset = client.post("/admin/reset").json()
    assert reset["ok"] is True and isinstance(reset["durationMs"], int)
    state = client.get("/admin/state").json()
    assert state["latencyMs"] == 0
    confirmations = client.get("/systems/supplier/confirmations").json()["items"]
    assert all(not c["_createdByAgent"] for c in confirmations)


def test_event_bus_emits_estate_changed():
    async def scenario():
        bus = EventBus()
        stream = bus.stream(ping_interval=0.05)
        assert await stream.__anext__() == ": connected\n\n"
        pending = asyncio.ensure_future(stream.__anext__())
        await asyncio.sleep(0)
        bus.publish("carrier", "bookings", "BK-260001", "created", "2026-12-16T00:00:00Z")
        chunk = await asyncio.wait_for(pending, 1)
        assert chunk.startswith("event: estate.changed\ndata: ")
        assert '"id": "BK-260001"' in chunk and '"action": "created"' in chunk
        assert await asyncio.wait_for(stream.__anext__(), 1) == ": ping\n\n"
        await stream.aclose()

    asyncio.run(scenario())


def test_events_endpoint_headers():
    from app.main import events

    resp = asyncio.run(events())
    assert resp.headers["cache-control"] == "no-cache"
    assert resp.headers["x-accel-buffering"] == "no"
    assert resp.media_type == "text/event-stream"
