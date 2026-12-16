"""Screen projections of the simulated systems (SAP-style field names on ERP screens)."""

from __future__ import annotations

from typing import Any, Callable

from .store import COLLECTIONS, SITE_NAMES, SYSTEM_LABELS, Store

_GBSTK = {
    "created": "A Open", "confirmed": "A Confirmed", "picking": "B In picking", "shipped": "B Shipped",
    "delivered": "C Delivered", "invoiced": "C Invoiced", "cancelled": "C Cancelled",
}

Columns = list[tuple[str, str]]
Projection = Callable[[Store, dict[str, Any]], dict[str, Any]]


def _customer_name(s: Store, party_id: str | None) -> str | None:
    if not party_id:
        return None
    customer = s.customer(party_id)
    return customer["name"] if customer else None


SCREENS: dict[tuple[str, str], tuple[Columns, Projection]] = {
    ("erp", "customers"): (
        [("KUNNR", "Customer"), ("NAME1", "Name"), ("ORT01", "City"), ("PSTLZ", "Postal code"), ("LAND1", "Ctry"),
         ("BUKRS", "Co. code"), ("KLIMK", "Credit limit"), ("SKFOR", "Exposure"), ("CRBLB", "Blocked")],
        lambda s, r: {"KUNNR": r["partyId"], "NAME1": r["name"], "ORT01": r["city"], "PSTLZ": r["postalCode"],
                      "LAND1": r["country"], "BUKRS": r["entity"], "KLIMK": r["creditLimit"],
                      "SKFOR": r["exposure"], "CRBLB": "X" if r["blocked"] else ""},
    ),
    ("erp", "products"): (
        [("MATNR", "Material"), ("MAKTX", "Description"), ("MATKL", "Matl group"), ("MEINS", "Base unit"),
         ("EAN11", "EAN/UPC"), ("UMREZ", "Pack size"), ("KBETR", "List price"), ("MSTAV", "Status"),
         ("NFMAT", "Follow-up matl")],
        lambda s, r: {"MATNR": r["sku"], "MAKTX": r["description"], "MATKL": r["materialGroup"], "MEINS": r["unit"],
                      "EAN11": r["ean"], "UMREZ": r["packSize"], "KBETR": r["listPrice"],
                      "MSTAV": "" if r["status"] == "active" else "DI Discontinued", "NFMAT": r["successorSku"] or ""},
    ),
    ("erp", "orders"): (
        [("VBELN", "Sales doc."), ("KUNNR", "Sold-to"), ("NAME1", "Customer"), ("ERDAT", "Created on"),
         ("NETWR", "Net value"), ("WAERK", "Curr."), ("GBSTK", "Status"), ("WERKS", "Plant"), ("LFDAT", "Deliv. date")],
        lambda s, r: {"VBELN": r["orderId"], "KUNNR": r["partyId"], "NAME1": r["customerName"], "ERDAT": r["date"],
                      "NETWR": r["value"], "WAERK": r["currency"], "GBSTK": _GBSTK.get(r["status"], r["status"]),
                      "WERKS": r["site"], "LFDAT": r["deliveryDate"]},
    ),
    ("erp", "invoices"): (
        [("VBELN", "Billing doc."), ("AUBEL", "Sales doc."), ("KUNRG", "Payer"), ("NAME1", "Customer"),
         ("FKDAT", "Billing date"), ("NETWR", "Net value"), ("MWSBK", "Tax amount"), ("WAERK", "Curr."),
         ("ZTERM", "Pay. terms")],
        lambda s, r: {"VBELN": r["invoiceId"], "AUBEL": r["orderId"], "KUNRG": r["partyId"], "NAME1": r["customerName"],
                      "FKDAT": r["date"], "NETWR": r["total"], "MWSBK": r["taxAmount"], "WAERK": r["currency"],
                      "ZTERM": r["paymentTerms"]},
    ),
    ("erp", "credit-notes"): (
        [("VBELN", "Credit memo"), ("VGBEL", "Ref. invoice"), ("AUBEL", "Sales doc."), ("KUNRG", "Payer"),
         ("NAME1", "Customer"), ("FKDAT", "Created on"), ("NETWR", "Net value"), ("AUGRU", "Order reason"),
         ("GBSTK", "Status")],
        lambda s, r: {"VBELN": r["creditNoteId"], "VGBEL": r["invoiceId"], "AUBEL": r["orderId"], "KUNRG": r["partyId"],
                      "NAME1": r["customerName"], "FKDAT": r["date"], "NETWR": r["amount"], "AUGRU": r["reason"],
                      "GBSTK": "A Draft" if r["status"] == "draft" else "C Posted"},
    ),
    ("erp", "purchase-orders"): (
        [("EBELN", "Purchasing doc."), ("LIFNR", "Vendor"), ("NAME1", "Vendor name"), ("MATNR", "Material"),
         ("MENGE", "PO quantity"), ("EINDT", "Deliv. date"), ("WERKS", "Plant"), ("NETWR", "Net value"),
         ("STATU", "Status")],
        lambda s, r: {"EBELN": r["poId"], "LIFNR": r["supplierId"], "NAME1": r["supplierName"], "MATNR": r["sku"],
                      "MENGE": r["quantity"], "EINDT": r["confirmedDate"], "WERKS": r["site"], "NETWR": r["value"],
                      "STATU": r["status"]},
    ),
    ("crm", "accounts"): (
        [("partyId", "Account"), ("name", "Name"), ("segment", "Segment"), ("city", "City"), ("tier", "Tier"),
         ("accountManager", "Account manager"), ("contactName", "Contact"), ("orders", "Orders"),
         ("lastOrder", "Last order")],
        lambda s, r: {"partyId": r["partyId"], "name": r["name"], "segment": r["segment"], "city": r["city"],
                      "tier": r["tier"], "accountManager": r["accountManager"], "contactName": r["contactName"],
                      "orders": len(r["orderIds"]), "lastOrder": r["orderIds"][-1] if r["orderIds"] else None},
    ),
    ("crm", "interactions"): (
        [("interactionId", "Interaction"), ("date", "Date"), ("customerName", "Account"), ("type", "Type"),
         ("channel", "Channel"), ("subject", "Subject"), ("owner", "Owner"), ("status", "Status")],
        lambda s, r: {"interactionId": r["interactionId"], "date": r["_createdAt"], "customerName": r["customerName"],
                      "type": r["type"], "channel": r["channel"], "subject": r["subject"], "owner": r["owner"],
                      "status": r["status"]},
    ),
    ("wms", "stock"): (
        [("sku", "SKU"), ("description", "Description"), ("site", "Warehouse"), ("bin", "Bin"), ("onHand", "On hand"),
         ("allocated", "Allocated"), ("free", "Free"), ("inTransit", "In transit")],
        lambda s, r: {"sku": r["sku"], "description": r["description"], "site": r["site"], "bin": r["bin"],
                      "onHand": r["onHand"], "allocated": r["allocated"], "free": max(0, r["onHand"] - r["allocated"]),
                      "inTransit": r["inTransit"]},
    ),
    ("wms", "transfers"): (
        [("transferId", "Transfer"), ("sku", "SKU"), ("quantity", "Qty"), ("fromSite", "From"), ("toSite", "To"),
         ("status", "Status"), ("eta", "ETA"), ("cost", "Cost (EUR)"), ("clientReference", "Reference")],
        lambda s, r: {k: r[k] for k in ("transferId", "sku", "quantity", "fromSite", "toSite", "status", "eta", "cost",
                                        "clientReference")},
    ),
    ("wms", "picking"): (
        [("pickId", "Pick task"), ("orderId", "Order"), ("customerName", "Customer"), ("site", "Warehouse"),
         ("status", "Status"), ("lineCount", "Lines"), ("units", "Units"), ("startedAt", "Started at")],
        lambda s, r: {k: r[k] for k in ("pickId", "orderId", "customerName", "site", "status", "lineCount", "units",
                                        "startedAt")},
    ),
    ("itsm", "tickets"): (
        [("ticketId", "Ticket"), ("title", "Title"), ("category", "Category"), ("priority", "Priority"),
         ("status", "Status"), ("requester", "Requester"), ("assignee", "Assignment group"), ("createdAt", "Opened")],
        lambda s, r: {"ticketId": r["ticketId"], "title": r["title"], "category": r["category"],
                      "priority": r["priority"], "status": r["status"], "requester": r["requester"],
                      "assignee": r["assignee"], "createdAt": r["_createdAt"]},
    ),
    ("itsm", "slots"): (
        [("slotId", "Slot"), ("start", "Start"), ("end", "End"), ("technician", "Technician"),
         ("serviceTypes", "Skills"), ("status", "Status"), ("bookedBy", "Booked by"), ("bookingId", "Booking")],
        lambda s, r: {"slotId": r["slotId"], "start": r["start"], "end": r["end"], "technician": r["technician"],
                      "serviceTypes": ", ".join(r["serviceTypes"]), "status": r["status"],
                      "bookedBy": _customer_name(s, r["bookedBy"]), "bookingId": r["bookingId"]},
    ),
}


def systems() -> list[dict[str, Any]]:
    return [{"system": system, "label": SYSTEM_LABELS[system], "collections": list(names)}
            for system, names in COLLECTIONS.items()]


def sites() -> dict[str, str]:
    return dict(SITE_NAMES)


def screen(s: Store, system: str, collection: str, limit: int = 200) -> dict[str, Any] | None:
    spec = SCREENS.get((system, collection))
    if spec is None:
        return None
    columns, project = spec
    records = sorted(s.coll(system, collection).values(), key=lambda r: (r["_updatedAt"], r["_seq"]), reverse=True)
    items = []
    for record in records[: max(1, limit)]:
        item = project(s, record)
        item.update({"_id": record["_id"], "_updatedAt": record["_updatedAt"],
                     "_createdByAgent": record["_createdByAgent"],
                     "_updatedByAgent": record.get("_updatedByAgent", False)})
        items.append(item)
    return {"system": system, "collection": collection, "total": len(records),
            "columns": [{"key": key, "label": label} for key, label in columns], "items": items}
