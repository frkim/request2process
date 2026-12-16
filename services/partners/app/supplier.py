"""Supplier agent "Voltis Industrie" (S-500): skills `quote` and `confirm_po`."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .store import BusinessError, Store, add_business_days, at, stable_hash, stable_int

SYSTEM = "supplier"
SUPPLIER_ID = "S-500"
SUPPLIER_NAME = "Voltis Industrie"
CURRENCY = "EUR"
QUOTE_VALIDITY_BUSINESS_DAYS = 10

# Supplier price list (EUR, net, delivered) and standard lead time in business days.
PRICE_LIST: dict[str, tuple[float, int]] = {
    "VLT-DJ16-1P": (7.90, 2),
    "AMP-DJ16-1P": (8.35, 3),
    "VLT-ID40-30": (37.20, 3),
    "KBL-RO2V-3G2.5-100": (101.50, 4),
    "KBL-ICTA-20-100": (30.90, 3),
    "LMX-PL600-40W": (43.20, 5),
    "LMX-PL600-36W-G2": (41.60, 3),
}

# Purchase orders placed with Voltis: sku, quantity, original date offset (D+n), slip (business days).
PURCHASE_ORDERS: dict[str, dict] = {
    "PO-77810": {"sku": "VLT-ID40-30", "quantity": 2000, "originalOffset": 3, "slip": 6,
                 "reason": "Retard d'approvisionnement composants (relais différentiels)"},
    "PO-77795": {"sku": "VLT-DJ16-1P", "quantity": 3000, "originalOffset": 4, "slip": 0, "reason": None},
    "PO-77802": {"sku": "KBL-RO2V-3G2.5-100", "quantity": 120, "originalOffset": 5, "slip": 0, "reason": None},
    "PO-77815": {"sku": "AMP-DJ16-1P", "quantity": 1500, "originalOffset": 7, "slip": 0, "reason": None},
}


class QuoteArgs(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    sku: str = Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9][A-Za-z0-9._/\-]*$")
    quantity: int = Field(gt=0, le=1_000_000)
    deliverTo: str = Field(min_length=2, max_length=40, pattern=r"^[A-Za-z0-9][A-Za-z0-9 ._\-]*$")
    requestId: str | None = Field(default=None, max_length=80)


class ConfirmPoArgs(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    poId: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9][A-Za-z0-9\-]*$")
    requestId: str | None = Field(default=None, max_length=80)


def _price_and_lead(sku: str, quantity: int) -> tuple[float, int]:
    if sku == "VLT-DJ16-1P":
        return 7.90, 2 if quantity <= 500 else 4
    if sku in PRICE_LIST:
        price, lead = PRICE_LIST[sku]
        return price, lead + (2 if quantity > 1000 else 0)
    # Unknown reference: deterministic pseudo-random price (5..200 EUR) and lead time (2..6 days).
    h = stable_int("price", sku)
    price = round(5 + (h % 19501) / 100, 2)
    lead = 2 + (h // 19501) % 5
    return price, lead


def quote(store: Store, args: QuoteArgs) -> dict:
    sku = args.sku.upper()
    deliver_to = args.deliverTo.upper()
    unit_price, lead = _price_and_lead(sku, args.quantity)
    quote_id = "Q-" + stable_hash("quote", store.today.isoformat(), sku, args.quantity, deliver_to)[:8].upper()
    data = {
        "quoteId": quote_id,
        "sku": sku,
        "quantity": args.quantity,
        "unitPrice": unit_price,
        "currency": CURRENCY,
        "deliveryDate": store.d(lead).isoformat(),
        "leadTimeDays": lead,
        "validUntil": store.d(QUOTE_VALIDITY_BUSINESS_DAYS).isoformat(),
    }
    store.upsert(SYSTEM, "quotes", quote_id, {
        **data,
        "deliverTo": deliver_to,
        "totalAmount": round(unit_price * args.quantity, 2),
        "requestId": args.requestId,
    })
    return data


def confirm_po(store: Store, args: ConfirmPoArgs) -> dict:
    po_id = args.poId.upper()
    po = PURCHASE_ORDERS.get(po_id)
    if po is None:
        raise BusinessError("not_found", f"Purchase order {po_id} is unknown to {SUPPLIER_NAME}")
    original = store.d(po["originalOffset"])
    confirmed = add_business_days(original, po["slip"])
    data = {
        "poId": po_id,
        "confirmedDate": confirmed.isoformat(),
        "quantity": po["quantity"],
        "status": "delayed" if po["slip"] > 0 else "confirmed",
        "sku": po["sku"],
        "originalDate": original.isoformat(),
        "delayDays": po["slip"],
        "reason": po["reason"],
    }
    store.upsert(SYSTEM, "confirmations", po_id, {**data, "requestId": args.requestId})
    return data


def seed(store: Store) -> None:
    """Historical quotes and confirmations so the screens are not empty at start."""
    history = [
        ("Q-H0001", "KBL-ICTA-20-100", 200, "PNO", -9),
        ("Q-H0002", "AMP-DJ16-1P", 600, "MRS", -6),
        ("Q-H0003", "VLT-ID40-30", 150, "LYS", -3),
    ]
    for quote_id, sku, qty, site, offset in history:
        price, lead = _price_and_lead(sku, qty)
        day = store.d(offset)
        store.upsert(SYSTEM, "quotes", quote_id, {
            "quoteId": quote_id, "sku": sku, "quantity": qty, "unitPrice": price, "currency": CURRENCY,
            "deliveryDate": add_business_days(day, lead).isoformat(), "leadTimeDays": lead,
            "validUntil": add_business_days(day, QUOTE_VALIDITY_BUSINESS_DAYS).isoformat(),
            "deliverTo": site, "totalAmount": round(price * qty, 2), "requestId": None,
        }, created_by_agent=False, updated_at=at(day, "09:30"), emit=False)
    for po_id in ("PO-77795", "PO-77802"):
        po = PURCHASE_ORDERS[po_id]
        original = store.d(po["originalOffset"])
        store.upsert(SYSTEM, "confirmations", po_id, {
            "poId": po_id, "confirmedDate": original.isoformat(), "quantity": po["quantity"],
            "status": "confirmed", "sku": po["sku"], "originalDate": original.isoformat(),
            "delayDays": 0, "reason": None, "requestId": None,
        }, created_by_agent=False, updated_at=at(store.d(-2), "14:05"), emit=False)
