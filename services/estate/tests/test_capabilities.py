from __future__ import annotations

from app.capabilities import CAPABILITIES, runtime
from app.store import add_business_days


def bday(n: int) -> str:
    return add_business_days(runtime.store.today, n).isoformat()


def test_all_contract_capabilities_registered():
    expected = {
        "party.resolve", "contract.get", "history.get", "product.search", "product.find_substitutes",
        "inventory.check", "sourcing.options", "price.get", "credit.get", "order.search", "order.create",
        "order.cancel", "order.update", "transfer.create", "invoice.get", "credit_note.propose",
        "purchase_order.update", "purchase_order.impact", "ticket.create", "schedule.slots", "slot.book",
    }
    assert set(CAPABILITIES) == expected


def test_envelope_and_correlation(client):
    response = client.post("/capabilities/credit.get", json={"partyId": "C-10021"},
                           headers={"X-Correlation-Id": "cid-123"})
    assert response.status_code == 200
    assert response.headers["x-correlation-id"] == "cid-123"
    body = response.json()
    assert body["ok"] is True and body["system"] == "erp" and isinstance(body["latencyMs"], int)


def test_unknown_capability_404(client):
    response = client.post("/capabilities/does.not_exist", json={})
    assert response.status_code == 404
    assert response.json() == {"ok": False, "error": {"code": "not_found", "message": "Unknown capability 'does.not_exist'"}}


def test_party_resolve(estate):
    data = estate.ok("party.resolve", {"address": "COMMANDES@elec-martin.example"})
    assert data["partyId"] == "C-10021" and data["verified"] is True and data["language"] == "fr"
    for key in ("name", "type", "entity", "segment", "contactName", "accountManager"):
        assert key in data
    assert estate.ok("party.resolve", {"address": "adv@voltis-industrie.example"})["type"] == "supplier"
    assert estate.error("party.resolve", {"address": "elec-martin.orders@mail-secure.example"}) == "not_found"
    assert estate.error("party.resolve", {}) == "invalid"


def test_contract_get(estate):
    data = estate.ok("contract.get", {"partyId": "C-10078"})
    for key in ("contractId", "priceListId", "paymentTerms", "incoterm", "currency", "allowAutoSubstitution",
                "acceptsPartialDelivery", "preferredSite", "slaHours", "tier"):
        assert key in data
    assert data["preferredSite"] == "LYS" and data["allowAutoSubstitution"] is False
    assert estate.error("contract.get", {"partyId": "C-99999"}) == "not_found"


def test_history_get(estate):
    data = estate.ok("history.get", {"partyId": "C-10021"})
    assert {o["orderId"] for o in data["orders"]} >= {"4471", "4502"}
    assert {"openCases", "lifetimeValue", "lastContactAt"} <= set(data)
    assert estate.error("history.get", {"partyId": "C-0"}) == "not_found"


def test_product_search(estate):
    items = estate.ok("product.search", {"reference": "VLT-DJ16-1P"})["items"]
    assert items[0]["sku"] == "VLT-DJ16-1P" and len(items) <= 5
    ean = runtime.store.product("KBL-ICTA-20-100")["ean"]
    assert estate.ok("product.search", {"ean": ean})["items"][0]["sku"] == "KBL-ICTA-20-100"
    items = estate.ok("product.search", {"query": "Dalle LED 600x600 40W 4000K"})["items"]
    assert items[0]["sku"] == "LMX-PL600-40W" and items[0]["status"] == "discontinued"
    assert items[0]["successorSku"] == "LMX-PL600-36W-G2"
    items = estate.ok("product.search", {"query": "Disjoncteur modulaire 1P+N 16A courbe C 6kA"})["items"]
    assert items[0]["sku"] == "VLT-DJ16-1P"
    assert estate.error("product.search", {}) == "invalid"


def test_substitutes(estate):
    subs = estate.ok("product.find_substitutes", {"sku": "VLT-DJ16-1P"})["substitutes"]
    assert subs[0]["sku"] == "AMP-DJ16-1P" and subs[0]["compatibility"] == 0.97
    assert subs[0]["declaredCompatible"] is True and subs[0]["priceDelta"] == 0.35
    subs = estate.ok("product.find_substitutes", {"sku": "LMX-PL600-40W"})["substitutes"]
    assert subs[0]["sku"] == "LMX-PL600-36W-G2" and subs[0]["compatibility"] == 0.95
    assert estate.error("product.find_substitutes", {"sku": "NOPE"}) == "not_found"


def test_inventory_check_s3(estate):
    lines = estate.ok("inventory.check", {"lines": [{"sku": "VLT-DJ16-1P", "quantity": 1000},
                                                    {"sku": "AMP-DJ16-1P", "quantity": 1000}],
                                          "preferredSite": "LYS"})["lines"]
    s3 = lines[0]
    assert s3["requested"] == 1000 and s3["shortfall"] == 1000 and s3["availableAtPreferred"] == 0
    assert s3["bySite"] == {"LYS": 0, "PNO": 500, "MRS": 120} and s3["preferredSite"] == "LYS"
    assert lines[1]["shortfall"] == 0 and lines[1]["promisedDate"] == bday(1)
    assert estate.error("inventory.check", {"lines": [], "preferredSite": "LYS"}) == "invalid"


def test_sourcing_options_s3(estate):
    options = estate.ok("sourcing.options", {"sku": "VLT-DJ16-1P", "quantity": 1000, "targetSite": "LYS"})["options"]
    pno = next(o for o in options if o["fromSite"] == "PNO")
    assert (pno["available"], pno["transferCost"], pno["leadTimeDays"]) == (500, 180.0, 1)
    assert next(o for o in options if o["fromSite"] == "MRS")["available"] == 120
    assert estate.error("sourcing.options", {"sku": "VLT-DJ16-1P", "quantity": 1, "targetSite": "XXX"}) == "invalid"


def test_price_and_credit(estate):
    prices = estate.ok("price.get", {"partyId": "C-10045", "skus": ["KBL-RO2V-3G2.5-100", "VLT-ID40-30"]})["prices"]
    assert prices[0] == {"sku": "KBL-RO2V-3G2.5-100", "contractPrice": 112.40, "listPrice": 128.00,
                         "currency": "EUR", "found": True}
    assert prices[1]["contractPrice"] == 39.90
    assert estate.error("price.get", {"partyId": "C-0", "skus": ["X"]}) == "not_found"
    credit = estate.ok("credit.get", {"partyId": "C-10112"})
    assert (credit["creditLimit"], credit["exposure"], credit["available"], credit["status"]) == (60000, 48000, 12000, "ok")
    assert estate.error("credit.get", {"partyId": "C-0"}) == "not_found"


def test_order_search(estate):
    order = estate.ok("order.search", {"orderId": "4471"})["orders"][0]
    assert order["status"] == "shipped" and "TA-88213457" in order["shipmentIds"] and order["carrier"] == "TransAlp"
    assert order["eta"] == bday(1)
    assert estate.ok("order.search", {"orderId": "4502"})["orders"][0]["status"] == "picking"
    assert len(estate.ok("order.search", {"partyId": "C-10021"})["orders"]) >= 2
    assert estate.error("order.search", {"orderId": "4471", "partyId": "C-10045"}) == "not_found"
    assert estate.error("order.search", {}) == "invalid"


def test_order_create_effects_and_idempotency(estate):
    s = runtime.store
    free_before = s.free("KBL-ICTA-20-100", "LYS")
    exposure_before = s.customer("C-10078")["exposure"]
    args = {"partyId": "C-10078", "lines": [{"sku": "KBL-ICTA-20-100", "quantity": 10, "unitPrice": 33.0,
                                             "site": "LYS", "promisedDate": bday(1)}],
            "clientReference": "IR-TEST-1", "deliveryMode": "single", "requestId": "REQ-T-1"}
    first = estate.ok("order.create", args, key="idem-1")
    assert first == {**first, "orderId": "4600", "status": "created", "value": 330.0, "replayed": False}
    second = estate.ok("order.create", args, key="idem-1")
    assert second["orderId"] == "4600" and second["replayed"] is True
    assert sum(1 for o in s.coll("erp", "orders").values() if o["clientReference"] == "IR-TEST-1") == 1
    assert s.free("KBL-ICTA-20-100", "LYS") == free_before - 10
    assert s.customer("C-10078")["exposure"] == exposure_before + 330.0
    assert "4600" in s.get("crm", "accounts", "C-10078")["orderIds"]
    assert s.get("erp", "orders", "4600")["_createdByAgent"] is True
    assert estate.ok("order.create", args, key="idem-2")["orderId"] == "4601"
    assert "4600" in {o["orderId"] for o in estate.ok("history.get", {"partyId": "C-10078"})["orders"]}


def test_order_create_errors(estate, client):
    response = client.post("/capabilities/order.create", json={"partyId": "C-10078", "lines": []})
    assert response.status_code == 400 and response.json()["error"]["code"] == "invalid"
    assert estate.error("order.create", {"partyId": "C-10078", "lines": []}, write=True) == "invalid"
    assert estate.error("order.create", {"partyId": "C-0", "lines": [{"sku": "X", "quantity": 1}]}, write=True) == "not_found"
    blocked = next(c["partyId"] for c in runtime.store.coll("erp", "customers").values() if c["blocked"])
    assert estate.error("order.create", {"partyId": blocked, "lines": [{"sku": "KBL-ICTA-20-100", "quantity": 1}]},
                        write=True) == "blocked"


def test_order_cancel(estate):
    s = runtime.store
    created = estate.ok("order.create", {"partyId": "C-10021", "lines": [{"sku": "VLT-DJ20-1P", "quantity": 24}]},
                        write=True)
    free_after_create = s.free("VLT-DJ20-1P", "LYS")
    data = estate.ok("order.cancel", {"orderId": created["orderId"], "reason": "Compensation"}, write=True)
    assert data["status"] == "cancelled"
    assert s.free("VLT-DJ20-1P", "LYS") == free_after_create + 24
    assert estate.error("order.cancel", {"orderId": "4471", "reason": "x"}, write=True) == "conflict"


def test_order_update_picking_and_conflict(estate):
    data = estate.ok("order.update", {"orderId": "4502", "changes": {"lines": [{"sku": "KBL-ICTA-20-100", "quantity": 12}]},
                                      "requestId": "REQ-S10"}, write=True)
    assert data["status"] == "picking" and data["pickingStarted"] is True
    order = runtime.store.get("erp", "orders", "4502")
    assert next(line for line in order["lines"] if line["sku"] == "KBL-ICTA-20-100")["quantity"] == 12
    assert estate.error("order.update", {"orderId": "4471", "changes": {"deliveryDate": bday(3)}}, write=True) == "conflict"
    assert estate.error("order.update", {"orderId": "4502", "changes": {}}, write=True) == "invalid"


def test_transfer_create(estate):
    s = runtime.store
    data = estate.ok("transfer.create", {"sku": "VLT-DJ16-1P", "quantity": 500, "fromSite": "PNO", "toSite": "LYS",
                                         "clientReference": "S3", "requestId": "REQ-S3"}, key="tr-1")
    assert data["transferId"].startswith("TR-") and data["eta"] == bday(1) and data["replayed"] is False
    assert s.free("VLT-DJ16-1P", "PNO") == 0
    assert s.stock("VLT-DJ16-1P", "LYS")["inTransit"] == 500
    assert s.get("wms", "transfers", data["transferId"])["status"] == "in-transit"
    assert estate.ok("transfer.create", {"sku": "VLT-DJ16-1P", "quantity": 500, "fromSite": "PNO", "toSite": "LYS"},
                     key="tr-1")["replayed"] is True
    assert estate.error("transfer.create", {"sku": "VLT-DJ16-1P", "quantity": 500, "fromSite": "PNO",
                                            "toSite": "LYS"}, write=True) == "conflict"


def test_invoice_and_credit_note(estate):
    inv = estate.ok("invoice.get", {"invoiceId": "INV-2026-08812"})["invoices"][0]
    assert inv["orderId"] == "4390" and inv["partyId"] == "C-10045" and "total" in inv and inv["lines"]
    assert estate.ok("invoice.get", {"orderId": "4390"})["invoices"][0]["invoiceId"] == "INV-2026-08812"
    assert estate.error("invoice.get", {"invoiceId": "INV-0"}) == "not_found"
    cn = estate.ok("credit_note.propose", {"invoiceId": "INV-2026-08812", "amount": 318.60,
                                           "reason": "2 couronnes endommagées", "requestId": "REQ-S9"}, write=True)
    assert cn["creditNoteId"].startswith("CN-2026-") and cn["status"] == "draft"
    assert runtime.store.get("erp", "credit-notes", cn["creditNoteId"])["amount"] == 318.60
    assert estate.error("credit_note.propose", {"invoiceId": "INV-2026-08812", "amount": -1, "reason": "x"},
                        write=True) == "invalid"


def test_purchase_order_update(estate):
    previous = runtime.store.get("erp", "purchase-orders", "PO-77810")["confirmedDate"]
    new_date = add_business_days(runtime.store.today, 9).isoformat()
    preview = estate.ok("purchase_order.impact", {"poId": "PO-77810", "newDate": new_date})
    assert sorted(preview["impactedOrders"]) == ["4510", "4512"]
    assert runtime.store.get("erp", "purchase-orders", "PO-77810")["confirmedDate"] == previous
    data = estate.ok("purchase_order.update", {"poId": "PO-77810", "newDate": new_date, "requestId": "REQ-S11"},
                     write=True)
    assert sorted(data["impactedOrders"]) == ["4510", "4512"]
    assert data["previousDate"] == previous and data["newDate"] == new_date
    assert runtime.store.get("erp", "purchase-orders", "PO-77810")["confirmedDate"] == new_date
    assert estate.error("purchase_order.update", {"poId": "PO-1", "newDate": new_date}, write=True) == "not_found"


def test_ticket_slots_and_booking(estate):
    ticket = estate.ok("ticket.create", {"title": "Maintenance préventive TGBT", "description": "S7",
                                         "requestId": "REQ-S7", "category": "maintenance"}, write=True)
    assert ticket["ticketId"].startswith("INC-")
    assert runtime.store.get("itsm", "tickets", ticket["ticketId"])["status"] == "new"
    slots = estate.ok("schedule.slots", {"partyId": "C-10150", "serviceType": "preventive-maintenance"})["slots"]
    assert slots and all({"slotId", "start", "end", "technician"} <= set(sl) for sl in slots)
    booking = estate.ok("slot.book", {"slotId": slots[0]["slotId"], "partyId": "C-10150", "requestId": "REQ-S7"},
                        write=True)
    assert booking["slotId"] == slots[0]["slotId"] and booking["bookingId"]
    assert estate.error("slot.book", {"slotId": slots[0]["slotId"], "partyId": "C-10150"}, write=True) == "conflict"
    remaining = estate.ok("schedule.slots", {"partyId": "C-10150", "serviceType": "preventive-maintenance"})["slots"]
    assert slots[0]["slotId"] not in {sl["slotId"] for sl in remaining}
    assert estate.error("ticket.create", {"description": "no title"}, write=True) == "invalid"
    assert estate.error("schedule.slots", {"partyId": "C-0"}) == "not_found"


def test_injected_failure_and_latency(client, estate):
    assert client.post("/admin/failure", json={"system": "erp", "enabled": True}).json()["failures"]["erp"] is True
    body = estate.call("credit.get", {"partyId": "C-10021"}, status=503)
    assert body["ok"] is False and body["error"]["code"] == "unavailable"
    assert estate.call("order.create", {"partyId": "C-10021", "lines": [{"sku": "KBL-ICTA-20-100", "quantity": 1}]},
                       write=True, status=503)["error"]["code"] == "unavailable"
    assert runtime.store.counters["order"] == 4600
    estate.ok("inventory.check", {"lines": [{"sku": "KBL-ICTA-20-100", "quantity": 1}], "preferredSite": "LYS"})
    client.post("/admin/failure", json={"system": "erp", "enabled": False})
    estate.ok("credit.get", {"partyId": "C-10021"})
    client.post("/admin/latency", json={"ms": 120})
    assert estate.call("credit.get", {"partyId": "C-10021"})["latencyMs"] >= 100
    state = client.get("/admin/state").json()
    assert state["latencyMs"] == 120 and state["failures"] == {"erp": False, "crm": False, "wms": False, "itsm": False}
    assert client.post("/admin/failure", json={"system": "sap", "enabled": True}).status_code == 400
