"""Capability handlers of the simulated estate and the shared execution pipeline."""

from __future__ import annotations

import asyncio
import copy
import datetime as dt
import logging
import math
import os
import re
import time
import unicodedata
from dataclasses import dataclass
from typing import Any, Callable

from .events import bus
from .seed import _add_interaction, _add_picking, generate, lane
from .store import SITES, SYSTEMS, Store, iso, public, utcnow

log = logging.getLogger("estate.capabilities")

CLOSED_STATUSES = ("shipped", "delivered", "invoiced")
OPEN_STATUSES = ("created", "confirmed", "picking")


class CapError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


# --------------------------------------------------------------------------- runtime state


def _today() -> dt.date:
    override = os.getenv("ESTATE_TODAY")
    if override:
        return dt.date.fromisoformat(override)
    return dt.date.today()


class Runtime:
    def __init__(self) -> None:
        self.latency_ms = 0
        self.failures: dict[str, bool] = {s: False for s in SYSTEMS}
        self.store: Store = Store(_today())
        self.reset()

    def reset(self) -> int:
        started = time.perf_counter()
        store = Store(_today())
        generate(store)
        store.drain_changes()
        self.store = store
        self.latency_ms = 0
        self.failures = {s: False for s in SYSTEMS}
        return int((time.perf_counter() - started) * 1000)

    def state(self) -> dict[str, Any]:
        return {
            "latencyMs": self.latency_ms,
            "failures": dict(self.failures),
            "counts": self.store.counts(),
            "today": self.store.today.isoformat(),
            "subscribers": bus.subscriber_count,
        }


runtime = Runtime()


# --------------------------------------------------------------------------- argument helpers


def _str(args: dict[str, Any], key: str, required: bool = True) -> str | None:
    value = args.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise CapError("invalid", f"'{key}' is required")
        return None
    return str(value).strip()


def _int(value: Any, key: str, minimum: int = 1) -> int:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise CapError("invalid", f"'{key}' must be a number") from None
    if not math.isfinite(number) or number != int(number) or int(number) < minimum:
        raise CapError("invalid", f"'{key}' must be an integer >= {minimum}")
    return int(number)


def _num(value: Any, key: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise CapError("invalid", f"'{key}' must be a number") from None
    if not math.isfinite(number) or number < 0:
        raise CapError("invalid", f"'{key}' must be a positive number")
    return number


def _site(value: Any, key: str) -> str:
    site = str(value or "").strip().upper()
    if site not in SITES:
        raise CapError("invalid", f"'{key}' must be one of {', '.join(SITES)}")
    return site


def _date(value: Any, key: str) -> dt.date:
    try:
        return dt.date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        raise CapError("invalid", f"'{key}' must be an ISO date (YYYY-MM-DD)") from None


def _list(args: dict[str, Any], key: str) -> list[Any]:
    value = args.get(key)
    if not isinstance(value, list) or not value:
        raise CapError("invalid", f"'{key}' must be a non-empty list")
    return value


def _customer(s: Store, party_id: str) -> dict[str, Any]:
    customer = s.customer(party_id)
    if customer is None:
        raise CapError("not_found", f"Customer {party_id} not found")
    return customer


def _order(s: Store, order_id: str) -> dict[str, Any]:
    order = s.get("erp", "orders", str(order_id))
    if order is None:
        raise CapError("not_found", f"Order {order_id} not found")
    return order


def _product(s: Store, sku: str) -> dict[str, Any]:
    product = s.product(sku)
    if product is None:
        raise CapError("not_found", f"Material {sku} not found")
    return product


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.replace("×", "x")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", text)


def _tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text.replace("×", "x")).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"(\d),(\d)", r"\1\2", text)
    return [t for t in re.split(r"[^a-z0-9]+", text) if len(t) >= 2 and t not in _STOP]


_STOP = {"de", "du", "des", "la", "le", "les", "et", "en", "pour", "avec", "un", "une", "the", "of", "for", "and",
         "ref", "reference", "mm", "pce", "x"}


# --------------------------------------------------------------------------- read capabilities


def party_resolve(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    address = _str(a, "address")
    match = re.search(r"<([^>]+)>", address)
    email = (match.group(1) if match else address).strip().lower()
    parties = list(s.coll("erp", "customers").values()) + list(s.suppliers.values())
    for party in parties:
        if party["email"].lower() == email:
            return {
                "partyId": party["partyId"], "name": party["name"], "type": party["type"],
                "entity": party["entity"], "language": party["language"], "segment": party["segment"],
                "verified": True, "contactName": party["contactName"], "accountManager": party["accountManager"],
                "address": party["email"], "country": party["country"],
            }
    raise CapError("not_found", f"No verified party for address {email}")


def contract_get(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    party_id = _str(a, "partyId")
    contract = s.contracts.get(party_id)
    if contract is None:
        raise CapError("not_found", f"No contract for party {party_id}")
    return {"partyId": party_id, **copy.deepcopy(contract)}


def history_get(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    party_id = _str(a, "partyId")
    if party_id in s.suppliers:
        pos = sorted((p for p in s.coll("erp", "purchase-orders").values() if p["supplierId"] == party_id),
                     key=lambda p: (p["orderDate"], p["_seq"]), reverse=True)
        return {
            "orders": [{"orderId": p["poId"], "date": p["orderDate"], "value": p["value"], "status": p["status"]}
                       for p in pos[:20]],
            "openCases": 0, "lifetimeValue": round(sum(p["value"] for p in pos), 2), "lastContactAt": None,
        }
    account = s.get("crm", "accounts", party_id)
    if account is None:
        raise CapError("not_found", f"Account {party_id} not found")
    orders = [s.get("erp", "orders", oid) for oid in account["orderIds"]]
    orders = sorted((o for o in orders if o), key=lambda o: (o["date"], o["_seq"]), reverse=True)
    interactions = [i for i in s.coll("crm", "interactions").values() if i["partyId"] == party_id]
    tickets = [t for t in s.coll("itsm", "tickets").values()
               if t.get("partyId") == party_id and t["status"] in ("new", "in-progress")]
    open_cases = sum(1 for i in interactions if i["type"] == "case" and i["status"] == "open") + len(tickets)
    return {
        "orders": [{"orderId": o["orderId"], "date": o["date"], "value": o["value"], "status": o["status"]}
                   for o in orders[:20]],
        "openCases": open_cases,
        "lifetimeValue": round(sum(o["value"] for o in orders if o["status"] != "cancelled"), 2),
        "lastContactAt": max((i["_createdAt"] for i in interactions), default=None),
        "totalOrders": len(orders),
    }


def _product_view(p: dict[str, Any]) -> dict[str, Any]:
    return {k: p[k] for k in ("sku", "ean", "description", "brand", "category", "unit", "packSize", "listPrice",
                              "status", "successorSku", "weightKg")}


def product_search(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    reference = _str(a, "reference", required=False)
    ean = _str(a, "ean", required=False)
    query = _str(a, "query", required=False)
    if not (reference or ean or query):
        raise CapError("invalid", "One of 'reference', 'ean' or 'query' is required")
    ref_norm = _norm(reference) if reference else ""
    ean_norm = re.sub(r"\D", "", ean) if ean else ""
    q_tokens = _tokens(query) if query else []
    scored: list[tuple[float, dict[str, Any]]] = []
    for p in s.coll("erp", "products").values():
        score = 0.0
        if ean_norm and p["ean"] == ean_norm:
            score = max(score, 1.0)
        if ref_norm:
            sku_norm = _norm(p["sku"])
            if ref_norm == sku_norm:
                score = max(score, 1.0)
            elif len(ref_norm) >= 4 and (ref_norm in sku_norm or sku_norm in ref_norm):
                score = max(score, 0.7 - 0.01 * abs(len(sku_norm) - len(ref_norm)))
        if q_tokens:
            haystack = _norm(f"{p['sku']} {p['description']} {p['brand']} {p['category']}")
            words = set(_tokens(f"{p['sku']} {p['description']} {p['brand']} {p['category']}"))
            matched = sum(1.0 if t in words else 0.6 if t in haystack else 0.0 for t in q_tokens)
            ratio = matched / len(q_tokens)
            desc_words = set(_tokens(p["description"]))
            coverage = len(desc_words & set(q_tokens)) / max(1, len(desc_words))
            if ratio >= 0.5:
                score = max(score, round(0.3 + 0.5 * ratio + 0.1 * coverage, 3))
        if score > 0:
            if p["status"] != "active":
                score -= 0.001
            scored.append((score, p))
    scored.sort(key=lambda item: (-item[0], item[1]["sku"]))
    return {"items": [{**_product_view(p), "matchScore": round(max(score, 0), 3)} for score, p in scored[:5]]}


def product_find_substitutes(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    sku = _str(a, "sku")
    original = _product(s, sku)
    result = []
    for sub_sku, compat in sorted(s.substitutes.get(sku, []), key=lambda x: -x[1]):
        sub = s.product(sub_sku)
        if sub is None or sub["status"] != "active":
            continue
        result.append({
            "sku": sub_sku, "description": sub["description"], "compatibility": compat,
            "priceDelta": round(sub["listPrice"] - original["listPrice"], 2), "declaredCompatible": True,
            "brand": sub["brand"], "listPrice": sub["listPrice"], "unit": sub["unit"], "packSize": sub["packSize"],
            "bySite": {site: s.free(sub_sku, site) for site in SITES},
        })
    return {"sku": sku, "status": original["status"], "substitutes": result}


def inventory_check(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    lines = _list(a, "lines")
    preferred = _site(a.get("preferredSite") or "LYS", "preferredSite")
    result = []
    for n, line in enumerate(lines):
        if not isinstance(line, dict):
            raise CapError("invalid", f"lines[{n}] must be an object")
        sku = _str(line, "sku")
        requested = _int(line.get("quantity"), f"lines[{n}].quantity", minimum=0)
        product = s.product(sku)
        if product is None:
            result.append({"sku": sku, "requested": requested, "bySite": {site: 0 for site in SITES},
                           "preferredSite": preferred, "availableAtPreferred": 0, "shortfall": requested,
                           "promisedDate": None, "known": False, "status": "unknown"})
            continue
        by_site = {site: s.free(sku, site) for site in SITES}
        available = by_site[preferred]
        shortfall = max(0, requested - available)
        if shortfall == 0:
            promised, status = s.bday(1), "available"
        else:
            covering = [lane(site, preferred)[1] for site in SITES
                        if site != preferred and by_site[site] >= shortfall]
            promised = s.bday(1 + min(covering)) if covering else s.bday(5)
            status = "partial" if available > 0 else "unavailable"
        result.append({
            "sku": sku, "requested": requested, "bySite": by_site, "preferredSite": preferred,
            "availableAtPreferred": available, "shortfall": shortfall, "promisedDate": promised.isoformat(),
            "known": True, "status": status, "productStatus": product["status"],
            "successorSku": product["successorSku"],
        })
    return {"lines": result}


def sourcing_options(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    sku = _str(a, "sku")
    _product(s, sku)
    quantity = _int(a.get("quantity"), "quantity")
    target = _site(a.get("targetSite"), "targetSite")
    options = []
    for site in SITES:
        if site == target:
            continue
        available = s.free(sku, site)
        if available <= 0:
            continue
        cost, lead = lane(site, target)
        options.append({
            "fromSite": site, "available": available, "transferCost": cost, "leadTimeDays": lead,
            "coversFullQuantity": available >= quantity, "eta": s.bday(lead).isoformat(),
        })
    options.sort(key=lambda o: (-o["available"], o["transferCost"]))
    return {"sku": sku, "quantity": quantity, "targetSite": target, "options": options}


def price_get(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    party_id = _str(a, "partyId")
    if s.customer(party_id) is None and party_id not in s.suppliers:
        raise CapError("not_found", f"Party {party_id} not found")
    skus = _list(a, "skus")
    prices = []
    for sku in skus:
        product = s.product(str(sku))
        if product is None:
            prices.append({"sku": sku, "contractPrice": None, "listPrice": None, "currency": "EUR", "found": False})
            continue
        prices.append({"sku": product["sku"], "contractPrice": s.contract_price(party_id, product["sku"]),
                       "listPrice": product["listPrice"], "currency": "EUR", "found": True})
    return {"partyId": party_id, "priceListId": s.contracts[party_id]["priceListId"], "prices": prices}


def credit_get(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    customer = _customer(s, _str(a, "partyId"))
    return {
        "partyId": customer["partyId"], "creditLimit": customer["creditLimit"], "exposure": customer["exposure"],
        "available": round(customer["creditLimit"] - customer["exposure"], 2),
        "status": "blocked" if customer["blocked"] else "ok", "currency": "EUR",
    }


def _order_view(s: Store, o: dict[str, Any]) -> dict[str, Any]:
    picking = s.get("wms", "picking", f"PK-{o['orderId']}")
    return {
        "orderId": o["orderId"], "partyId": o["partyId"], "customerName": o["customerName"], "date": o["date"],
        "value": o["value"], "currency": o["currency"], "status": o["status"],
        "lines": [{k: line[k] for k in ("lineNo", "sku", "description", "quantity", "unit", "unitPrice", "amount",
                                        "site", "promisedDate")} for line in o["lines"]],
        "deliveryDate": o["deliveryDate"], "site": o["site"], "shipmentIds": list(o["shipmentIds"]),
        "carrier": o["carrier"], "eta": o["eta"], "clientReference": o["clientReference"],
        "deliveryMode": o["deliveryMode"], "pickingStatus": picking["status"] if picking else None,
        "invoiceIds": list(o.get("invoiceIds", [])),
    }


def order_search(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    party_id = _str(a, "partyId", required=False)
    order_id = _str(a, "orderId", required=False)
    if not (party_id or order_id):
        raise CapError("invalid", "One of 'partyId' or 'orderId' is required")
    if order_id:
        order = s.get("erp", "orders", order_id.lstrip("#"))
        if order is None or (party_id and order["partyId"] != party_id):
            raise CapError("not_found", f"Order {order_id} not found")
        return {"orders": [_order_view(s, order)]}
    _customer(s, party_id)
    orders = sorted((o for o in s.coll("erp", "orders").values() if o["partyId"] == party_id),
                    key=lambda o: (o["date"], o["_seq"]), reverse=True)
    return {"orders": [_order_view(s, o) for o in orders[:50]]}


def invoice_get(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    invoice_id = _str(a, "invoiceId", required=False)
    order_id = _str(a, "orderId", required=False)
    party_id = _str(a, "partyId", required=False)
    if not (invoice_id or order_id):
        raise CapError("invalid", "One of 'invoiceId' or 'orderId' is required")
    if invoice_id:
        invoice = s.get("erp", "invoices", invoice_id)
        if invoice is None or (party_id and invoice["partyId"] != party_id):
            raise CapError("not_found", f"Invoice {invoice_id} not found")
        invoices = [invoice]
    else:
        order = _order(s, order_id)
        if party_id and order["partyId"] != party_id:
            raise CapError("not_found", f"Order {order_id} not found")
        invoices = [s.get("erp", "invoices", i) for i in order.get("invoiceIds", [])]
    return {"invoices": [copy.deepcopy(public(i)) for i in invoices if i]}


_SERVICE_TYPES = {
    "preventive-maintenance": ("preventive", "preventif", "preventive maintenance", "maintenance preventive",
                               "maintenance"),
    "corrective-maintenance": ("corrective", "repair", "depannage", "breakdown", "curative"),
    "installation": ("installation", "install", "mise en service"),
    "thermography": ("thermography", "thermographie", "thermal"),
}


def _service_type(value: str | None) -> str | None:
    if not value:
        return None
    key = _norm(value)
    for name, aliases in _SERVICE_TYPES.items():
        if key == _norm(name) or any(_norm(alias) in key for alias in aliases):
            return name
    return None


def schedule_slots(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    party_id = _str(a, "partyId")
    _customer(s, party_id)
    service_type = _service_type(_str(a, "serviceType", required=False))
    slots = sorted((sl for sl in s.coll("itsm", "slots").values() if sl["status"] == "free"
                    and (service_type is None or service_type in sl["serviceTypes"])), key=lambda sl: sl["start"])
    return {
        "serviceType": service_type,
        "slots": [{"slotId": sl["slotId"], "start": sl["start"], "end": sl["end"], "technician": sl["technician"],
                   "serviceTypes": list(sl["serviceTypes"])} for sl in slots[:10]],
    }


# --------------------------------------------------------------------------- write capabilities


def _allocate(s: Store, line: dict[str, Any]) -> None:
    stock = s.stock(line["sku"], line["site"])
    free = s.free(line["sku"], line["site"])
    allocated = min(free, line["quantity"])
    line["allocatedQty"] = allocated
    line["backorderQty"] = line["quantity"] - allocated
    if stock is not None and allocated:
        stock["allocated"] += allocated
        s.touch("wms", "stock", f"{line['sku']}@{line['site']}")


def _release(s: Store, line: dict[str, Any]) -> None:
    qty = int(line.get("allocatedQty") or 0)
    stock = s.stock(line["sku"], line["site"])
    if qty and stock is not None:
        stock["allocated"] = max(0, stock["allocated"] - qty)
        s.touch("wms", "stock", f"{line['sku']}@{line['site']}")
    line["allocatedQty"] = 0


def _set_exposure(s: Store, party_id: str, delta: float) -> None:
    if not delta:
        return
    customer = s.customer(party_id)
    customer["exposure"] = round(max(0.0, customer["exposure"] + delta), 2)
    s.touch("erp", "customers", party_id)


def _interaction(s: Store, party_id: str, kind: str, subject: str, order_id: str | None = None) -> None:
    iid = f"INT-{s.next_id('interaction')}"
    _add_interaction(s, iid, party_id, kind, "agent", subject, "closed", None, by_agent=True, track=True,
                     order_id=order_id)
    s.touch("crm", "accounts", party_id)


def _build_line(s: Store, party_id: str, contract: dict[str, Any], raw: Any, n: int, line_no: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise CapError("invalid", f"lines[{n}] must be an object")
    sku = _str(raw, "sku")
    product = _product(s, sku)
    quantity = _int(raw.get("quantity"), f"lines[{n}].quantity")
    unit_price = raw.get("unitPrice")
    unit_price = s.contract_price(party_id, sku) if unit_price is None else round(_num(unit_price, f"lines[{n}].unitPrice"), 2)
    site = _site(raw.get("site") or contract["preferredSite"], f"lines[{n}].site")
    promised = _date(raw["promisedDate"], f"lines[{n}].promisedDate") if raw.get("promisedDate") else s.bday(1)
    return {
        "lineNo": line_no, "sku": sku, "description": product["description"], "quantity": quantity,
        "unit": product["unit"], "unitPrice": unit_price, "amount": round(quantity * unit_price, 2), "site": site,
        "promisedDate": promised.isoformat(), "allocatedQty": 0, "backorderQty": 0,
    }


def _history(order: dict[str, Any], action: str, detail: str) -> None:
    order["history"].append({"at": iso(utcnow()), "action": action, "detail": detail})


def order_create(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    party_id = _str(a, "partyId")
    customer = _customer(s, party_id)
    if customer["blocked"]:
        raise CapError("blocked", f"Customer {party_id} is blocked for new orders (credit block)")
    contract = s.contracts[party_id]
    raw_lines = _list(a, "lines")
    mode = str(a.get("deliveryMode") or "single")
    if mode not in ("single", "split"):
        raise CapError("invalid", "'deliveryMode' must be 'single' or 'split'")
    lines = [_build_line(s, party_id, contract, raw, n, (n + 1) * 10) for n, raw in enumerate(raw_lines)]
    order_id = str(s.next_id("order"))
    for line in lines:
        _allocate(s, line)
    value = round(sum(line["amount"] for line in lines), 2)
    delivery = max(line["promisedDate"] for line in lines)
    sites = sorted({line["site"] for line in lines})
    order = {
        "orderId": order_id, "partyId": party_id, "customerName": customer["name"], "date": s.today.isoformat(),
        "value": value, "currency": "EUR", "status": "created", "lines": lines, "deliveryDate": delivery,
        "site": lines[0]["site"] if len(sites) == 1 else sites[0], "shipmentIds": [], "carrier": None, "eta": None,
        "clientReference": _str(a, "clientReference", required=False), "deliveryMode": mode,
        "requestId": _str(a, "requestId", required=False), "history": [],
    }
    _history(order, "created", f"Created with {len(lines)} lines")
    s.put("erp", "orders", order_id, order, by_agent=True, track=True)
    _add_picking(s, order, "planned", None, track=True)
    s.get("crm", "accounts", party_id)["orderIds"].append(order_id)
    _interaction(s, party_id, "order", f"Commande {order_id} enregistrée ({value:.2f} EUR)", order_id)
    _set_exposure(s, party_id, value)
    return {
        "orderId": order_id, "status": "created", "value": value, "currency": "EUR", "deliveryDate": delivery,
        "lines": [{k: line[k] for k in ("lineNo", "sku", "quantity", "unitPrice", "site", "promisedDate",
                                        "allocatedQty", "backorderQty")} for line in lines],
        "replayed": False,
    }


def order_cancel(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    order = _order(s, _str(a, "orderId"))
    reason = _str(a, "reason", required=False) or "Cancelled on request"
    if order["status"] == "cancelled":
        return {"orderId": order["orderId"], "status": "cancelled", "alreadyCancelled": True}
    if order["status"] in CLOSED_STATUSES:
        raise CapError("conflict", f"Order {order['orderId']} is {order['status']} and can no longer be cancelled")
    for line in order["lines"]:
        _release(s, line)
    order["status"] = "cancelled"
    order["cancelReason"] = reason
    _history(order, "cancelled", reason)
    s.touch("erp", "orders", order["orderId"])
    picking = s.get("wms", "picking", f"PK-{order['orderId']}")
    if picking:
        picking["status"] = "cancelled"
        s.touch("wms", "picking", picking["pickId"])
    _set_exposure(s, order["partyId"], -order["value"])
    _interaction(s, order["partyId"], "order", f"Commande {order['orderId']} annulée : {reason}", order["orderId"])
    return {"orderId": order["orderId"], "status": "cancelled"}


def order_update(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    order = _order(s, _str(a, "orderId"))
    changes = a.get("changes")
    if not isinstance(changes, dict) or not changes:
        raise CapError("invalid", "'changes' must be a non-empty object")
    if order["status"] in CLOSED_STATUSES or order["status"] == "cancelled":
        raise CapError("conflict", f"Order {order['orderId']} is {order['status']}; changes are no longer possible")
    contract = s.contracts[order["partyId"]]
    changes = dict(changes)
    line_changes = list(changes.pop("lines", None) or changes.pop("lineChanges", None) or [])
    if "sku" in changes and "quantity" in changes:
        line_changes.append({"sku": changes.pop("sku"), "quantity": changes.pop("quantity"),
                             **({"unitPrice": changes.pop("unitPrice")} if "unitPrice" in changes else {})})
    remove = [str(x) for x in (changes.pop("removeSkus", None) or [])]
    applied: list[str] = []

    new_site = _site(changes.pop("site"), "changes.site") if changes.get("site") else None
    new_date = _date(changes.pop("deliveryDate"), "changes.deliveryDate") if changes.get("deliveryDate") else None
    mode = changes.pop("deliveryMode", None)
    if mode is not None and mode not in ("single", "split"):
        raise CapError("invalid", "'changes.deliveryMode' must be 'single' or 'split'")
    prepared = []
    for n, raw in enumerate(line_changes):
        if not isinstance(raw, dict) or not (raw.get("sku") or raw.get("lineNo")):
            raise CapError("invalid", f"changes.lines[{n}] needs 'sku' or 'lineNo'")
        if raw.get("sku"):
            _product(s, str(raw["sku"]))
        prepared.append(raw)

    old_value = order["value"]
    lines = copy.deepcopy(order["lines"])
    for raw in prepared:
        existing = next((ln for ln in lines if (raw.get("lineNo") and ln["lineNo"] == raw.get("lineNo"))
                         or (raw.get("sku") and ln["sku"] == raw.get("sku"))), None)
        quantity = _int(raw.get("quantity", existing["quantity"] if existing else 0), "quantity", minimum=0)
        if existing and quantity == 0:
            lines.remove(existing)
        elif existing:
            existing["quantity"] = quantity
            if raw.get("unitPrice") is not None:
                existing["unitPrice"] = round(_num(raw["unitPrice"], "unitPrice"), 2)
            existing["amount"] = round(quantity * existing["unitPrice"], 2)
        elif quantity > 0:
            line_no = max((ln["lineNo"] for ln in lines), default=0) + 10
            lines.append(_build_line(s, order["partyId"], contract, {**raw, "quantity": quantity}, 0, line_no))
    if prepared:
        applied.append("lines")
    if remove:
        lines = [ln for ln in lines if ln["sku"] not in remove]
        applied.append("removeSkus")
    if not lines:
        raise CapError("invalid", "An order must keep at least one line; use order.cancel instead")
    for line in order["lines"]:
        _release(s, line)
    order["lines"] = lines
    if new_site:
        for line in lines:
            line["site"] = new_site
        order["site"] = new_site
        applied.append("site")
    if new_date:
        for line in lines:
            line["promisedDate"] = new_date.isoformat()
        applied.append("deliveryDate")
    order["deliveryDate"] = max(line["promisedDate"] for line in lines)
    if mode is not None:
        order["deliveryMode"] = mode
        applied.append("deliveryMode")
    if changes.get("clientReference"):
        order["clientReference"] = str(changes.pop("clientReference"))
        applied.append("clientReference")
    if changes:
        order.setdefault("otherChanges", {}).update(changes)
        applied.extend(sorted(changes))
    for line in lines:
        _allocate(s, line)
    order["value"] = round(sum(line["amount"] for line in lines), 2)
    order["requestId"] = _str(a, "requestId", required=False) or order.get("requestId")
    _history(order, "updated", f"Changed: {', '.join(applied)}")
    s.touch("erp", "orders", order["orderId"])
    picking = s.get("wms", "picking", f"PK-{order['orderId']}")
    if picking:
        picking["lineCount"] = len(lines)
        picking["units"] = sum(line["quantity"] for line in lines)
        s.touch("wms", "picking", picking["pickId"])
    _set_exposure(s, order["partyId"], order["value"] - old_value)
    _interaction(s, order["partyId"], "order", f"Commande {order['orderId']} modifiée ({', '.join(applied)})",
                 order["orderId"])
    return {"orderId": order["orderId"], "status": order["status"], "value": order["value"],
            "deliveryDate": order["deliveryDate"], "changed": applied,
            "pickingStarted": order["status"] == "picking", "replayed": False}


def transfer_create(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    sku = _str(a, "sku")
    product = _product(s, sku)
    quantity = _int(a.get("quantity"), "quantity")
    src = _site(a.get("fromSite"), "fromSite")
    dst = _site(a.get("toSite"), "toSite")
    if src == dst:
        raise CapError("invalid", "'fromSite' and 'toSite' must differ")
    free = s.free(sku, src)
    if free < quantity:
        raise CapError("conflict", f"Only {free} free units of {sku} at {src}")
    cost, lead = lane(src, dst)
    source, target = s.stock(sku, src), s.stock(sku, dst)
    source["onHand"] -= quantity
    target["inTransit"] += quantity
    s.touch("wms", "stock", f"{sku}@{src}")
    s.touch("wms", "stock", f"{sku}@{dst}")
    transfer_id = f"TR-{s.next_id('transfer')}"
    eta = s.bday(lead).isoformat()
    s.put("wms", "transfers", transfer_id, {
        "transferId": transfer_id, "sku": sku, "description": product["description"], "quantity": quantity,
        "fromSite": src, "toSite": dst, "status": "in-transit", "eta": eta, "cost": cost,
        "clientReference": _str(a, "clientReference", required=False),
        "requestId": _str(a, "requestId", required=False),
    }, by_agent=True, track=True)
    return {"transferId": transfer_id, "eta": eta, "status": "in-transit", "cost": cost, "leadTimeDays": lead,
            "replayed": False}


def credit_note_propose(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    invoice_id = _str(a, "invoiceId")
    invoice = s.get("erp", "invoices", invoice_id)
    if invoice is None:
        raise CapError("not_found", f"Invoice {invoice_id} not found")
    amount = round(_num(a.get("amount"), "amount"), 2)
    if amount <= 0 or amount > invoice["totalInclTax"]:
        raise CapError("invalid", f"'amount' must be > 0 and <= {invoice['totalInclTax']}")
    cn_id = f"CN-2026-{s.next_id('credit_note'):05d}"
    s.put("erp", "credit-notes", cn_id, {
        "creditNoteId": cn_id, "invoiceId": invoice_id, "orderId": invoice["orderId"],
        "partyId": invoice["partyId"], "customerName": invoice["customerName"], "amount": amount,
        "currency": "EUR", "reason": _str(a, "reason", required=False) or "", "status": "draft",
        "date": s.today.isoformat(), "requestId": _str(a, "requestId", required=False),
        "lines": copy.deepcopy(a.get("lines")) if isinstance(a.get("lines"), list) else [],
    }, by_agent=True, track=True)
    return {"creditNoteId": cn_id, "status": "draft", "amount": amount, "currency": "EUR",
            "invoiceId": invoice_id, "replayed": False}


def purchase_order_update(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    po_id = _str(a, "poId")
    po = s.get("erp", "purchase-orders", po_id)
    if po is None:
        raise CapError("not_found", f"Purchase order {po_id} not found")
    new_date = _date(a.get("newDate"), "newDate")
    new_qty = _int(a["newQuantity"], "newQuantity") if a.get("newQuantity") is not None else None
    previous = po["confirmedDate"]
    po["history"].append({"at": iso(utcnow()), "previousDate": previous, "newDate": new_date.isoformat(),
                          "previousQuantity": po["quantity"], "newQuantity": new_qty or po["quantity"]})
    po["confirmedDate"] = new_date.isoformat()
    if new_qty is not None:
        po["quantity"] = new_qty
        po["value"] = round(new_qty * po["unitPrice"], 2)
    po["status"] = "rescheduled" if new_date.isoformat() != previous else "updated"
    s.touch("erp", "purchase-orders", po_id)

    candidates = [s.get("erp", "orders", oid) for oid in po["peggedOrders"]]
    candidates += [o for o in s.coll("erp", "orders").values()
                   if o["orderId"] not in po["peggedOrders"] and o["status"] in OPEN_STATUSES
                   and any(ln["sku"] == po["sku"] and ln["site"] == po["site"] and ln["backorderQty"] > 0
                           for ln in o["lines"])]
    needed = 0
    impacted = []
    for order in candidates:
        if order is None or order["status"] not in OPEN_STATUSES:
            continue
        qty = sum(ln["quantity"] for ln in order["lines"] if ln["sku"] == po["sku"])
        needed += qty
        late = order["deliveryDate"] < new_date.isoformat()
        short = new_qty is not None and needed > new_qty
        if late or short:
            impacted.append(order)
            order["supplyRisk"] = {"poId": po_id, "newDate": new_date.isoformat(), "reason": "late" if late else "quantity"}
            s.touch("erp", "orders", order["orderId"])
    return {
        "poId": po_id, "status": po["status"], "previousDate": previous, "newDate": new_date.isoformat(),
        "delayDays": (new_date - dt.date.fromisoformat(previous)).days, "quantity": po["quantity"],
        "impactedOrders": [o["orderId"] for o in impacted],
        "impactedDetails": [{"orderId": o["orderId"], "partyId": o["partyId"], "customerName": o["customerName"],
                             "deliveryDate": o["deliveryDate"],
                             "quantity": sum(ln["quantity"] for ln in o["lines"] if ln["sku"] == po["sku"])}
                            for o in impacted],
        "replayed": False,
    }


def purchase_order_impact(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    """Read-only preview of the customer orders a new PO date would impact (no state change)."""
    po_id = _str(a, "poId")
    po = s.get("erp", "purchase-orders", po_id)
    if po is None:
        raise CapError("not_found", f"Purchase order {po_id} not found")
    new_date = _date(a.get("newDate"), "newDate")
    candidates = [s.get("erp", "orders", oid) for oid in po["peggedOrders"]]
    candidates += [o for o in s.coll("erp", "orders").values()
                   if o["orderId"] not in po["peggedOrders"] and o["status"] in OPEN_STATUSES
                   and any(ln["sku"] == po["sku"] and ln["site"] == po["site"] and ln["backorderQty"] > 0
                           for ln in o["lines"])]
    impacted = [o for o in candidates
                if o is not None and o["status"] in OPEN_STATUSES and o["deliveryDate"] < new_date.isoformat()]
    return {
        "poId": po_id, "currentDate": po["confirmedDate"], "newDate": new_date.isoformat(),
        "impactedOrders": [o["orderId"] for o in impacted],
        "impactedDetails": [{"orderId": o["orderId"], "partyId": o["partyId"], "customerName": o["customerName"],
                             "deliveryDate": o["deliveryDate"],
                             "quantity": sum(ln["quantity"] for ln in o["lines"] if ln["sku"] == po["sku"])}
                            for o in impacted],
    }


_TICKET_GROUPS = {"it": "Support IT", "facility": "Services généraux", "maintenance": "Maintenance terrain",
                  "service-request": "Centre de services", "logistics": "Logistique", "billing": "Comptabilité clients"}


def ticket_create(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    title = _str(a, "title")
    category = (_str(a, "category", required=False) or "service-request").lower()
    party_id = _str(a, "partyId", required=False)
    requester = _str(a, "requester", required=False)
    if party_id:
        requester = requester or _customer(s, party_id)["name"]
    ticket_id = f"INC-{s.next_id('ticket'):07d}"
    s.put("itsm", "tickets", ticket_id, {
        "ticketId": ticket_id, "title": title, "description": _str(a, "description", required=False) or "",
        "category": category, "priority": _str(a, "priority", required=False) or "normal", "status": "new",
        "requester": requester or "Request2Process", "partyId": party_id,
        "assignee": _TICKET_GROUPS.get(category, "Centre de services"),
        "requestId": _str(a, "requestId", required=False), "slotId": _str(a, "slotId", required=False),
    }, by_agent=True, track=True)
    return {"ticketId": ticket_id, "status": "new", "replayed": False}


def slot_book(s: Store, a: dict[str, Any]) -> dict[str, Any]:
    slot_id = _str(a, "slotId")
    party_id = _str(a, "partyId")
    slot = s.get("itsm", "slots", slot_id)
    if slot is None:
        raise CapError("not_found", f"Slot {slot_id} not found")
    _customer(s, party_id)
    if slot["status"] != "free":
        raise CapError("conflict", f"Slot {slot_id} is already booked")
    booking_id = f"SB-{s.next_id('booking')}"
    slot.update({"status": "booked", "bookedBy": party_id, "bookingId": booking_id,
                 "requestId": _str(a, "requestId", required=False)})
    s.touch("itsm", "slots", slot_id)
    return {"bookingId": booking_id, "slotId": slot_id, "start": slot["start"], "end": slot["end"],
            "technician": slot["technician"], "replayed": False}


# --------------------------------------------------------------------------- registry and pipeline


@dataclass(frozen=True)
class Capability:
    name: str
    system: str
    write: bool
    handler: Callable[[Store, dict[str, Any]], dict[str, Any]]


CAPABILITIES: dict[str, Capability] = {c.name: c for c in [
    Capability("party.resolve", "crm", False, party_resolve),
    Capability("contract.get", "erp", False, contract_get),
    Capability("history.get", "crm", False, history_get),
    Capability("product.search", "erp", False, product_search),
    Capability("product.find_substitutes", "erp", False, product_find_substitutes),
    Capability("inventory.check", "wms", False, inventory_check),
    Capability("sourcing.options", "wms", False, sourcing_options),
    Capability("price.get", "erp", False, price_get),
    Capability("credit.get", "erp", False, credit_get),
    Capability("order.search", "erp", False, order_search),
    Capability("order.create", "erp", True, order_create),
    Capability("order.cancel", "erp", True, order_cancel),
    Capability("order.update", "erp", True, order_update),
    Capability("transfer.create", "wms", True, transfer_create),
    Capability("invoice.get", "erp", False, invoice_get),
    Capability("credit_note.propose", "erp", True, credit_note_propose),
    Capability("purchase_order.update", "erp", True, purchase_order_update),
    Capability("purchase_order.impact", "erp", False, purchase_order_impact),
    Capability("ticket.create", "itsm", True, ticket_create),
    Capability("schedule.slots", "itsm", False, schedule_slots),
    Capability("slot.book", "itsm", True, slot_book),
]}


def _error(code: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"ok": False, "error": {"code": code, "message": message}, **extra}


async def execute(
    name: str, args: Any, idempotency_key: str | None = None, correlation_id: str | None = None
) -> tuple[int, dict[str, Any]]:
    """Run a capability and return (HTTP status, envelope)."""
    cap = CAPABILITIES.get(name)
    if cap is None:
        return 404, _error("not_found", f"Unknown capability '{name}'")
    started = time.perf_counter()

    def elapsed() -> int:
        return int((time.perf_counter() - started) * 1000)

    if cap.write and not idempotency_key:
        return 400, _error("invalid", "Idempotency-Key header is required for write capabilities",
                           system=cap.system, latencyMs=elapsed())
    if args is None:
        args = {}
    if not isinstance(args, dict):
        return 400, _error("invalid", "Request body must be a JSON object", system=cap.system, latencyMs=elapsed())
    if runtime.latency_ms > 0:
        await asyncio.sleep(runtime.latency_ms / 1000)
    if runtime.failures.get(cap.system):
        log.warning("injected failure %s system=%s correlation=%s", name, cap.system, correlation_id)
        return 503, _error("unavailable", f"{cap.system.upper()} is unavailable (injected failure)",
                           system=cap.system, latencyMs=elapsed())
    store = runtime.store
    if cap.write:
        cached = store.idempotency.get((name, idempotency_key))
        if cached is not None:
            data = copy.deepcopy(cached)
            data["replayed"] = True
            log.info("capability %s replayed key=%s correlation=%s", name, idempotency_key, correlation_id)
            return 200, {"ok": True, "data": data, "system": cap.system, "latencyMs": elapsed()}
    try:
        data = cap.handler(store, args)
    except CapError as exc:
        store.drain_changes()
        log.info("capability %s business error %s correlation=%s", name, exc.code, correlation_id)
        return 200, _error(exc.code, exc.message, system=cap.system, latencyMs=elapsed())
    except Exception:  # noqa: BLE001 - surface unexpected bugs as an envelope, never crash the demo
        store.drain_changes()
        log.exception("capability %s failed correlation=%s", name, correlation_id)
        return 500, _error("unavailable", "Internal error in the simulated system", system=cap.system,
                           latencyMs=elapsed())
    if cap.write:
        data.setdefault("replayed", False)
        store.idempotency[(name, idempotency_key)] = copy.deepcopy(data)
    bus.publish_changes(store.drain_changes())
    log.info("capability %s ok system=%s correlation=%s", name, cap.system, correlation_id)
    return 200, {"ok": True, "data": data, "system": cap.system, "latencyMs": elapsed()}
