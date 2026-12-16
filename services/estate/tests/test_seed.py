from __future__ import annotations

import copy

from app.capabilities import runtime
from app.store import SITES, add_business_days, public


def _snapshot() -> dict:
    s = runtime.store
    return {
        "data": {sys: {c: {k: public(r) for k, r in recs.items()} for c, recs in colls.items()}
                 for sys, colls in s.data.items()},
        "contracts": copy.deepcopy(s.contracts),
        "prices": copy.deepcopy(s.price_lists),
        "substitutes": copy.deepcopy(s.substitutes),
    }


def test_reset_is_deterministic_and_fast(client):
    first = _snapshot()
    response = client.post("/admin/reset")
    assert response.json()["ok"] is True
    assert response.json()["durationMs"] < 2000
    assert _snapshot() == first


def test_volumes():
    s = runtime.store
    assert 35 <= len(s.coll("erp", "customers")) <= 45
    assert 200 <= len(s.coll("erp", "products")) <= 250
    assert len(s.coll("erp", "orders")) == 300
    assert 50 <= len(s.coll("crm", "interactions")) <= 70
    assert 20 <= len(s.coll("itsm", "tickets")) <= 30
    assert len(s.coll("wms", "stock")) == 3 * len(s.coll("erp", "products"))
    assert s.counters["order"] == 4600
    eans = [p["ean"] for p in s.coll("erp", "products").values()]
    assert len(set(eans)) == len(eans)
    for ean in eans:
        digits = [int(d) for d in ean]
        assert len(digits) == 13 and sum(d * (3 if i % 2 else 1) for i, d in enumerate(digits)) % 10 == 0
    emails = [c["email"] for c in s.coll("erp", "customers").values()]
    assert len(set(emails)) == len(emails)


def test_free_stock_guarantee():
    s = runtime.store
    explicit = {("VLT-DJ16-1P", site) for site in SITES}
    for p in s.coll("erp", "products").values():
        if p["status"] != "active":
            continue
        for site in SITES:
            if (p["sku"], site) not in explicit:
                assert s.free(p["sku"], site) >= 300, (p["sku"], site)


def test_notable_customers():
    s = runtime.store
    expected = {
        "C-10021": ("Électricité Martin SARL", "commandes@elec-martin.example", "fr", "FR01"),
        "C-10045": ("Bati-Pro Distribution", "achats@batipro.example", "fr", "FR01"),
        "C-10078": ("Installelec Rhône", "appro@installelec-rhone.example", "fr", "FR01"),
        "C-10112": ("Habitat Énergie Services", "commandes@habitat-energie.example", "fr", "FR01"),
        "C-10150": ("Groupe Hospitalier Saint-Luc", "services.techniques@gh-saintluc.example", "fr", "FR01"),
        "C-20003": ("Instalaciones Levante S.L.", "pedidos@inst-levante.example", "es", "ES01"),
        "C-30007": ("Northbridge Facilities Ltd", "orders@northbridge-fm.example", "en", "FR01"),
    }
    for pid, (name, email, lang, entity) in expected.items():
        c = s.customer(pid)
        assert (c["name"], c["email"], c["language"], c["entity"]) == (name, email, lang, entity)
    assert (s.customer("C-10021")["creditLimit"], s.customer("C-10021")["exposure"]) == (150000, 42300)
    assert (s.customer("C-10078")["creditLimit"], s.customer("C-10078")["exposure"]) == (250000, 61000)
    assert (s.customer("C-10112")["creditLimit"], s.customer("C-10112")["exposure"]) == (60000, 48000)
    assert s.customer("C-10078")["postalCode"] == "69800"
    c78 = s.contracts["C-10078"]
    assert (c78["preferredSite"], c78["acceptsPartialDelivery"], c78["allowAutoSubstitution"]) == ("LYS", True, False)
    assert s.contracts["C-10150"]["serviceContracts"][0]["contractId"] == "SVC-2026-031"
    assert s.suppliers["S-500"]["email"] == "adv@voltis-industrie.example"
    assert s.suppliers["S-500"]["name"] == "Voltis Industrie"
    assert all(s.customer(p)["email"] != "elec-martin.orders@mail-secure.example" for p in s.coll("erp", "customers"))


def test_notable_products_prices_and_stock():
    s = runtime.store
    expected = {
        "VLT-DJ16-1P": ("Disjoncteur modulaire 1P+N 16A courbe C 6kA", "PCE", 12, 9.80, "active", None),
        "AMP-DJ16-1P": ("Disjoncteur 1P+N 16A courbe C 6kA (Ampera)", "PCE", 12, 10.15, "active", None),
        "KBL-RO2V-3G2.5-100": ("Câble R2V 3G2,5 mm² couronne 100 m", "ROL", 1, 128.00, "active", None),
        "VLT-ID40-30": ("Interrupteur différentiel 2P 40A 30mA type AC", "PCE", 6, 46.50, "active", None),
        "LMX-PL600-40W": ("Dalle LED 600×600 40W 4000K", "PCE", 4, 54.00, "discontinued", "LMX-PL600-36W-G2"),
        "LMX-PL600-36W-G2": ("Dalle LED 600×600 36W 4000K UGR<19 G2", "PCE", 4, 52.00, "active", None),
        "KBL-ICTA-20-100": ("Gaine ICTA 20 mm couronne 100 m", "ROL", 1, 38.90, "active", None),
    }
    for sku, values in expected.items():
        p = s.product(sku)
        assert (p["description"], p["unit"], p["packSize"], p["listPrice"], p["status"], p["successorSku"]) == values
    assert [s.free("VLT-DJ16-1P", site) for site in SITES] == [0, 500, 120]
    assert s.free("AMP-DJ16-1P", "LYS") == 2400
    assert s.contract_price("C-10078", "VLT-DJ16-1P") == 8.45
    assert s.contract_price("C-10045", "KBL-RO2V-3G2.5-100") == 112.40
    assert s.contract_price("C-10045", "VLT-ID40-30") == 39.90
    for sku, p in s.coll("erp", "products").items():
        ratio = s.contract_price("C-10021", sku) / p["listPrice"]
        assert 0.81 <= ratio <= 0.93


def test_notable_orders_invoice_and_po():
    s = runtime.store
    o4471 = s.get("erp", "orders", "4471")
    assert (o4471["partyId"], o4471["status"], o4471["carrier"]) == ("C-10021", "shipped", "TransAlp")
    assert "TA-88213457" in o4471["shipmentIds"]
    assert o4471["eta"] == add_business_days(s.today, 1).isoformat()
    assert s.get("erp", "orders", "4502")["status"] == "picking"
    assert s.get("erp", "orders", "4502")["partyId"] == "C-10021"
    assert s.get("erp", "orders", "4390")["partyId"] == "C-10045"
    inv = s.get("erp", "invoices", "INV-2026-08812")
    assert inv["orderId"] == "4390" and inv["partyId"] == "C-10045"
    reel = next(line for line in inv["lines"] if line["sku"] == "KBL-RO2V-3G2.5-100")
    freight = next(line for line in inv["lines"] if line["sku"] == "FRAIS-TRANSPORT")
    assert reel["unitPrice"] == 112.40 and reel["quantity"] >= 2
    assert round(2 * reel["unitPrice"] + 2 * freight["unitPrice"], 2) == 318.60
    po = s.get("erp", "purchase-orders", "PO-77810")
    assert (po["supplierId"], po["sku"], po["quantity"]) == ("S-500", "VLT-ID40-30", 2000)
    for oid in ("4510", "4512"):
        order = s.get("erp", "orders", oid)
        assert order["status"] == "confirmed"
        assert any(line["sku"] == "VLT-ID40-30" for line in order["lines"])
    ids = [int(o) for o in s.coll("erp", "orders")]
    assert max(ids) < 4600
