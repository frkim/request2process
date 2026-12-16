"""Carrier agent "TransAlp Logistique": skills `delivery_options`, `book`, `track`, `proof_of_delivery`."""

from __future__ import annotations

import random
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .store import SEED, BusinessError, Store, add_business_days, at, stable_hash, stable_int, utc_now_iso

SYSTEM = "carrier"
CARRIER_NAME = "TransAlp Logistique"
CURRENCY = "EUR"

SINGLE_BASE_COST = 145.0
SPLIT_BASE_COST = 95.0
COST_PER_KG = 0.12

HUBS = {
    "PNO": "Gonesse (95) — Hub TransAlp Paris-Nord",
    "LYS": "Lyon Corbas (69) — Hub TransAlp Rhône-Alpes",
    "MRS": "Vitrolles (13) — Hub TransAlp Provence",
}
DESTINATIONS = [
    ("69100", "Villeurbanne (69)", "LYS"), ("38000", "Grenoble (38)", "LYS"), ("42000", "Saint-Étienne (42)", "LYS"),
    ("59000", "Lille (59)", "PNO"), ("75012", "Paris 12e (75)", "PNO"), ("93200", "Saint-Denis (93)", "PNO"),
    ("13008", "Marseille 8e (13)", "MRS"), ("06200", "Nice (06)", "MRS"), ("34000", "Montpellier (34)", "MRS"),
    ("44000", "Nantes (44)", "PNO"), ("31000", "Toulouse (31)", "MRS"), ("21000", "Dijon (21)", "LYS"),
]
SIGNATORIES = ["J. Moreau", "S. Lefebvre", "A. Dubois", "C. Laurent", "P. Girard", "N. Roux",
               "L. Fontaine", "E. Chevalier", "R. Mercier", "T. Blanc"]
RESERVED_ORDERS = {"4390", "4471", "4502", "4510", "4512"}


class DeliveryOptionsArgs(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    fromSite: str = Field(min_length=2, max_length=16, pattern=r"^[A-Za-z0-9\-]+$")
    toPostalCode: str = Field(min_length=2, max_length=10, pattern=r"^[A-Za-z0-9 \-]+$")
    weightKg: float = Field(ge=0, le=30000)
    parcels: int = Field(default=1, ge=1, le=500)
    splitAllowed: bool = False
    readyDates: list[date] = Field(min_length=1, max_length=10)
    requestId: str | None = Field(default=None, max_length=80)


class BookArgs(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    optionId: str = Field(min_length=4, max_length=40, pattern=r"^OPT-[A-Za-z0-9\-]+$")
    orderId: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9\-]+$")
    requestId: str | None = Field(default=None, max_length=80)
    clientReference: str | None = Field(default=None, min_length=1, max_length=120)

    @model_validator(mode="after")
    def _needs_reference(self):
        if not self.clientReference and not self.requestId:
            raise ValueError("clientReference (or requestId) is required for idempotency")
        return self


class TrackArgs(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    orderId: str | None = Field(default=None, min_length=1, max_length=40, pattern=r"^[A-Za-z0-9\-]+$")
    trackingNumber: str | None = Field(default=None, min_length=3, max_length=40, pattern=r"^[A-Za-z0-9\-]+$")
    requestId: str | None = Field(default=None, max_length=80)

    @model_validator(mode="after")
    def _needs_key(self):
        if not self.orderId and not self.trackingNumber:
            raise ValueError("orderId or trackingNumber is required")
        return self


class PodArgs(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    orderId: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9\-]+$")
    requestId: str | None = Field(default=None, max_length=80)


# ---------------------------------------------------------------------- skills
def delivery_options(store: Store, args: DeliveryOptionsArgs) -> dict:
    ready = sorted({max(d, store.today) for d in args.readyDates})
    weight = round(args.weightKg, 3)
    key = (args.fromSite.upper(), args.toPostalCode.upper(), weight, args.parcels,
           ",".join(d.isoformat() for d in ready))

    def make(mode: str, shipments: list[dict]) -> dict:
        option_id = "OPT-" + stable_hash("option", mode, *key)[:8].upper()
        option = {
            "optionId": option_id,
            "mode": mode,
            "shipments": shipments,
            "totalCost": round(sum(s["cost"] for s in shipments), 2),
            "deliveryDate": max(s["date"] for s in shipments),
            "currency": CURRENCY,
            "carrier": CARRIER_NAME,
        }
        store.options[option_id] = {
            **option, "fromSite": key[0], "toPostalCode": key[1], "weightKg": weight, "parcels": args.parcels,
        }
        return option

    single_date = add_business_days(ready[-1], 1).isoformat()
    options = [make("single", [{"date": single_date, "cost": round(SINGLE_BASE_COST + COST_PER_KG * weight, 2)}])]
    if args.splitAllowed and len(ready) > 1:
        per_kg = weight / len(ready)
        options.append(make("split", [
            {"date": add_business_days(d, 1).isoformat(), "cost": round(SPLIT_BASE_COST + COST_PER_KG * per_kg, 2)}
            for d in ready
        ]))
    return {"options": options}


def book(store: Store, args: BookArgs) -> dict:
    reference = args.clientReference or args.requestId
    with store.lock:
        existing = store.bookings_by_ref.get(reference)
        if existing is not None:
            return {"bookingId": existing["bookingId"], "trackingNumbers": list(existing["trackingNumbers"]),
                    "replayed": True}
        option = store.options.get(args.optionId.upper())
        if option is None:
            raise BusinessError("not_found", f"Delivery option {args.optionId} is unknown or expired")
        store.booking_counter += 1
        booking_id = f"BK-{260000 + store.booking_counter}"
        tracking_numbers = []
        for index, shipment in enumerate(option["shipments"]):
            n = stable_int("tracking", booking_id, index) % 10**8
            while _find_shipment(store, f"TA-{n:08d}") is not None:
                n = (n + 1) % 10**8
            tracking = f"TA-{n:08d}"
            tracking_numbers.append(tracking)
            store.upsert(SYSTEM, "shipments", tracking, {
                "trackingNumber": tracking, "orderId": args.orderId, "status": "booked",
                "eta": shipment["date"], "fromSite": option["fromSite"], "toPostalCode": option["toPostalCode"],
                "lastLocation": HUBS.get(option["fromSite"], option["fromSite"]),
                "events": [{"at": utc_now_iso(), "location": HUBS.get(option["fromSite"], option["fromSite"]),
                            "status": "booked"}],
                "bookingId": booking_id, "deliveredAt": None, "signedBy": None, "reservation": None,
            })
        record = {
            "bookingId": booking_id, "orderId": args.orderId, "optionId": option["optionId"],
            "mode": option["mode"], "trackingNumbers": tracking_numbers, "totalCost": option["totalCost"],
            "currency": CURRENCY, "clientReference": reference, "requestId": args.requestId,
            "status": "booked",
        }
        store.bookings_by_ref[reference] = record
        store.upsert(SYSTEM, "bookings", booking_id, record)
    return {"bookingId": booking_id, "trackingNumbers": tracking_numbers, "replayed": False}


def track(store: Store, args: TrackArgs) -> dict:
    shipments = store.records(SYSTEM, "shipments")
    if args.trackingNumber:
        wanted = args.trackingNumber.upper()
        matches = [s for s in shipments if s["trackingNumber"] == wanted]
    else:
        matches = [s for s in shipments if s["orderId"] == args.orderId]
    if not matches:
        key = args.trackingNumber or args.orderId
        raise BusinessError("not_found", f"No TransAlp shipment found for {key}")
    matches.sort(key=lambda s: s["trackingNumber"])
    return {"shipments": [{
        "trackingNumber": s["trackingNumber"], "orderId": s["orderId"], "status": s["status"],
        "eta": s["eta"], "carrier": CARRIER_NAME,
        "events": [dict(e) for e in s["events"]],
    } for s in matches]}


def proof_of_delivery(store: Store, args: PodArgs) -> dict:
    shipments = [s for s in store.records(SYSTEM, "shipments") if s["orderId"] == args.orderId]
    if not shipments:
        raise BusinessError("not_found", f"No TransAlp shipment found for order {args.orderId}")
    delivered = [s for s in shipments if s["status"] == "delivered"]
    if not delivered:
        raise BusinessError("not_found", f"Order {args.orderId} has not been delivered yet")
    latest = max(delivered, key=lambda s: s["deliveredAt"])
    return {"orderId": args.orderId, "deliveredAt": latest["deliveredAt"], "signedBy": latest["signedBy"],
            "reservation": latest["reservation"], "trackingNumber": latest["trackingNumber"]}


def _find_shipment(store: Store, tracking: str) -> dict | None:
    return store.get(SYSTEM, "shipments", tracking)


# ---------------------------------------------------------------------- seed
def _seed_shipment(store: Store, record: dict) -> None:
    last = record["events"][-1]
    record["lastLocation"] = last["location"]
    store.upsert(SYSTEM, "shipments", record["trackingNumber"], record,
                 created_by_agent=False, updated_at=last["at"], emit=False)


def seed(store: Store) -> None:
    d = store.d
    # S8: order 4471 (Électricité Martin), in transit, ETA D+1.
    _seed_shipment(store, {
        "trackingNumber": "TA-88213457", "orderId": "4471", "status": "in_transit", "eta": d(1).isoformat(),
        "fromSite": "PNO", "toPostalCode": "69003", "bookingId": None,
        "deliveredAt": None, "signedBy": None, "reservation": None,
        "events": [
            {"at": at(d(-2), "15:10"), "location": HUBS["PNO"], "status": "label_created"},
            {"at": at(d(-2), "17:45"), "location": HUBS["PNO"], "status": "picked_up"},
            {"at": at(d(-2), "22:30"), "location": HUBS["PNO"], "status": "departed_hub"},
            {"at": at(d(-1), "05:50"), "location": HUBS["LYS"], "status": "arrived_at_hub"},
            {"at": at(d(-1), "08:20"), "location": HUBS["LYS"],
             "status": "sorted_for_delivery"},
        ],
    })
    # S9: order 4390 (Bati-Pro), delivered three business days ago with a reservation.
    delivered_day = d(-3)
    _seed_shipment(store, {
        "trackingNumber": "TA-87954120", "orderId": "4390", "status": "delivered",
        "eta": delivered_day.isoformat(), "fromSite": "LYS", "toPostalCode": "69200", "bookingId": None,
        "deliveredAt": at(delivered_day, "10:42"), "signedBy": "M. Garcia",
        "reservation": "2 couronnes de câble endommagées (emballage écrasé)",
        "events": [
            {"at": at(d(-5), "16:00"), "location": HUBS["LYS"], "status": "label_created"},
            {"at": at(d(-5), "18:10"), "location": HUBS["LYS"], "status": "picked_up"},
            {"at": at(d(-4), "06:05"), "location": HUBS["LYS"], "status": "arrived_at_hub"},
            {"at": at(delivered_day, "07:30"), "location": "Vénissieux (69)", "status": "out_for_delivery"},
            {"at": at(delivered_day, "10:42"), "location": "Vénissieux (69)", "status": "delivered_with_reservation"},
        ],
    })

    rng = random.Random(SEED)
    candidates = [str(n) for n in range(4300, 4600) if str(n) not in RESERVED_ORDERS]
    for order_id in sorted(rng.sample(candidates, 30), key=int):
        oid = int(order_id)
        postal, city, dest_site = rng.choice(DESTINATIONS)
        origin = rng.choice(["LYS", "PNO", "MRS"])
        age = max(0, (4600 - oid) // 9 + rng.randint(-1, 1))  # business days since pick-up
        pickup = d(-age) if age > 0 else store.today
        tracking = f"TA-{rng.randint(80_000_000, 89_999_999):08d}"
        transit = 1 if origin == dest_site else 2
        events = [
            {"at": at(add_business_days(pickup, -1) if age > 0 else pickup, "16:30"),
             "location": HUBS[origin], "status": "label_created"},
            {"at": at(pickup, "18:00"), "location": HUBS[origin], "status": "picked_up"},
        ]
        if origin != dest_site:
            events.append({"at": at(pickup, "22:15"), "location": HUBS[origin], "status": "departed_hub"})
        arrival = add_business_days(pickup, transit - 1) if transit > 1 else pickup
        delivery_day = add_business_days(pickup, transit)
        record = {"trackingNumber": tracking, "orderId": order_id, "fromSite": origin, "toPostalCode": postal,
                  "bookingId": None, "deliveredAt": None, "signedBy": None, "reservation": None}
        if delivery_day < store.today:
            if origin != dest_site:
                events.append({"at": at(arrival, "06:10"), "location": HUBS[dest_site], "status": "arrived_at_hub"})
            events.append({"at": at(delivery_day, "07:40"), "location": city, "status": "out_for_delivery"})
            hhmm = f"{rng.randint(9, 16):02d}:{rng.randint(0, 59):02d}"
            events.append({"at": at(delivery_day, hhmm), "location": city, "status": "delivered"})
            record.update(status="delivered", eta=delivery_day.isoformat(), deliveredAt=at(delivery_day, hhmm),
                          signedBy=rng.choice(SIGNATORIES))
        elif delivery_day == store.today:
            if origin != dest_site:
                events.append({"at": at(arrival, "06:10"), "location": HUBS[dest_site], "status": "arrived_at_hub"})
            events.append({"at": at(store.today, "07:40"), "location": city, "status": "out_for_delivery"})
            record.update(status="out_for_delivery", eta=store.today.isoformat())
        else:
            record.update(status="in_transit", eta=delivery_day.isoformat())
        record["events"] = events
        _seed_shipment(store, record)
