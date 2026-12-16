"""In-memory store for the simulated estate (ERP, CRM, WMS, ITSM)."""

from __future__ import annotations

import datetime as dt
from typing import Any

SITES: tuple[str, ...] = ("LYS", "PNO", "MRS")
SITE_NAMES = {
    "LYS": "Lyon Saint-Priest",
    "PNO": "Paris-Nord Gonesse",
    "MRS": "Marseille Vitrolles",
}
SYSTEMS: tuple[str, ...] = ("erp", "crm", "wms", "itsm")

COLLECTIONS: dict[str, list[str]] = {
    "erp": ["customers", "products", "orders", "invoices", "credit-notes", "purchase-orders"],
    "crm": ["accounts", "interactions"],
    "wms": ["stock", "transfers", "picking"],
    "itsm": ["tickets", "slots"],
}

SYSTEM_LABELS = {
    "erp": "ERP (SAP-style)",
    "crm": "CRM",
    "wms": "WMS",
    "itsm": "ITSM",
}


def add_business_days(day: dt.date, n: int) -> dt.date:
    step = 1 if n >= 0 else -1
    remaining = abs(n)
    while remaining:
        day += dt.timedelta(days=step)
        if day.weekday() < 5:
            remaining -= 1
    return day


def iso(ts: dt.datetime) -> str:
    return ts.astimezone(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def at_time(day: dt.date, hour: int, minute: int = 0) -> dt.datetime:
    return dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=dt.timezone.utc)


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def public(record: dict[str, Any]) -> dict[str, Any]:
    """Return a record without internal metadata keys."""
    return {k: v for k, v in record.items() if not k.startswith("_")}


class Store:
    def __init__(self, today: dt.date) -> None:
        self.today = today
        self.data: dict[str, dict[str, dict[str, dict[str, Any]]]] = {
            system: {name: {} for name in names} for system, names in COLLECTIONS.items()
        }
        self.contracts: dict[str, dict[str, Any]] = {}
        self.suppliers: dict[str, dict[str, Any]] = {}
        self.price_lists: dict[str, dict[str, Any]] = {}
        self.substitutes: dict[str, list[tuple[str, float]]] = {}
        self.idempotency: dict[tuple[str, str], dict[str, Any]] = {}
        self.changes: list[dict[str, Any]] = []
        self.counters: dict[str, int] = {}
        self._seq = 0

    # ----- relative dates -------------------------------------------------
    def bday(self, n: int) -> dt.date:
        return add_business_days(self.today, n)

    # ----- collections ----------------------------------------------------
    def coll(self, system: str, name: str) -> dict[str, dict[str, Any]]:
        return self.data[system][name]

    def get(self, system: str, name: str, record_id: str) -> dict[str, Any] | None:
        return self.data[system][name].get(record_id)

    def next_id(self, counter: str) -> int:
        value = self.counters[counter]
        self.counters[counter] = value + 1
        return value

    def put(
        self,
        system: str,
        name: str,
        record_id: str,
        record: dict[str, Any],
        *,
        at: dt.datetime | None = None,
        by_agent: bool = False,
        track: bool = False,
    ) -> dict[str, Any]:
        """Insert a record. Seed inserts pass `at`; live writes pass `track=True`."""
        self._seq += 1
        stamp = iso(at or utcnow())
        record["_id"] = record_id
        record["_createdAt"] = stamp
        record["_updatedAt"] = stamp
        record["_createdByAgent"] = by_agent
        record["_seq"] = self._seq
        self.data[system][name][record_id] = record
        if track:
            self._change(system, name, record_id, "created", stamp)
        return record

    def touch(self, system: str, name: str, record_id: str, *, by_agent: bool = True) -> None:
        record = self.data[system][name][record_id]
        self._seq += 1
        stamp = iso(utcnow())
        record["_updatedAt"] = stamp
        record["_seq"] = self._seq
        if by_agent:
            record["_updatedByAgent"] = True
        self._change(system, name, record_id, "updated", stamp)

    def _change(self, system: str, name: str, record_id: str, action: str, stamp: str) -> None:
        for change in self.changes:
            if (change["system"], change["collection"], change["id"]) == (system, name, record_id):
                change["at"] = stamp
                return
        self.changes.append(
            {"system": system, "collection": name, "id": record_id, "action": action, "at": stamp}
        )

    def drain_changes(self) -> list[dict[str, Any]]:
        changes, self.changes = self.changes, []
        return changes

    # ----- domain helpers -------------------------------------------------
    def customer(self, party_id: str) -> dict[str, Any] | None:
        return self.data["erp"]["customers"].get(party_id)

    def product(self, sku: str) -> dict[str, Any] | None:
        return self.data["erp"]["products"].get(sku)

    def stock(self, sku: str, site: str) -> dict[str, Any] | None:
        return self.data["wms"]["stock"].get(f"{sku}@{site}")

    def free(self, sku: str, site: str) -> int:
        rec = self.stock(sku, site)
        if rec is None:
            return 0
        return max(0, int(rec["onHand"]) - int(rec["allocated"]))

    def contract_price(self, party_id: str, sku: str) -> float | None:
        product = self.product(sku)
        if product is None:
            return None
        plist = self.price_lists.get(party_id)
        if plist is None:
            return product["listPrice"]
        explicit = plist["prices"].get(sku)
        if explicit is not None:
            return explicit
        return round(product["listPrice"] * plist["factor"], 2)

    def counts(self) -> dict[str, int]:
        return {
            f"{system}.{name}": len(records)
            for system, colls in self.data.items()
            for name, records in colls.items()
        }
