"""In-memory state of the partner agents (deterministic, seed 20261216)."""

from __future__ import annotations

import hashlib
import threading
from datetime import date, datetime, timedelta, timezone
from typing import Any

SEED = 20261216
SYSTEMS = ("supplier", "carrier")

SITE_LABELS = {
    "LYS": "Lyon Saint-Priest",
    "PNO": "Paris-Nord Gonesse",
    "MRS": "Marseille Vitrolles",
}


class BusinessError(Exception):
    """A business error returned as `ok: false` (MCP) or a JSON-RPC error (A2A)."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def add_business_days(start: date, days: int) -> date:
    """Add (or subtract, when negative) business days, skipping Saturdays and Sundays."""
    current = start
    step = 1 if days >= 0 else -1
    remaining = abs(days)
    while remaining > 0:
        current += timedelta(days=step)
        if current.weekday() < 5:
            remaining -= 1
    return current


def stable_hash(*parts: Any) -> str:
    raw = "|".join(str(p) for p in (SEED, *parts))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def stable_int(*parts: Any) -> int:
    return int(stable_hash(*parts)[:12], 16)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def at(day: date, hhmm: str) -> str:
    return f"{day.isoformat()}T{hhmm}:00Z"


class Store:
    """Collections shown on the partner screens plus the indexes used by the skills."""

    def __init__(self, publish=None):
        self._lock = threading.RLock()
        self._publish = publish
        self.latency_ms = 0
        self.failures = {s: False for s in SYSTEMS}
        self.reset()

    # ------------------------------------------------------------------ lifecycle
    def reset(self) -> None:
        from . import carrier, supplier  # local import avoids a cycle

        with self._lock:
            self.today = date.today()
            self._seq = 0
            self.collections: dict[tuple[str, str], dict[str, dict]] = {
                ("supplier", "quotes"): {},
                ("supplier", "confirmations"): {},
                ("carrier", "bookings"): {},
                ("carrier", "shipments"): {},
            }
            self.options: dict[str, dict] = {}
            self.bookings_by_ref: dict[str, dict] = {}
            self.booking_counter = 0
            self.tasks: dict[str, dict] = {}
            self.latency_ms = 0
            self.failures = {s: False for s in SYSTEMS}
            supplier.seed(self)
            carrier.seed(self)

    def d(self, business_days: int) -> date:
        """Business-day offset from today (D+n)."""
        return add_business_days(self.today, business_days)

    # ------------------------------------------------------------------ records
    def upsert(
        self,
        system: str,
        collection: str,
        record_id: str,
        record: dict,
        created_by_agent: bool = True,
        updated_at: str | None = None,
        emit: bool = True,
    ) -> dict:
        with self._lock:
            coll = self.collections[(system, collection)]
            action = "updated" if record_id in coll else "created"
            self._seq += 1
            stamp = updated_at or utc_now_iso()
            previous = coll.get(record_id, {})
            stored = {
                **record,
                "_id": record_id,
                "_updatedAt": stamp,
                "_createdByAgent": previous.get("_createdByAgent", created_by_agent)
                if action == "updated"
                else created_by_agent,
                "_seq": self._seq,
            }
            coll[record_id] = stored
        if emit and self._publish is not None:
            self._publish(system, collection, record_id, action, stamp)
        return stored

    def get(self, system: str, collection: str, record_id: str) -> dict | None:
        return self.collections[(system, collection)].get(record_id)

    def records(self, system: str, collection: str) -> list[dict]:
        return list(self.collections[(system, collection)].values())

    def list_items(self, system: str, collection: str, limit: int) -> list[dict]:
        with self._lock:
            items = sorted(
                self.collections[(system, collection)].values(),
                key=lambda r: (r["_updatedAt"], r["_seq"]),
                reverse=True,
            )[:limit]
        return [{k: v for k, v in item.items() if k != "_seq"} for item in items]

    def counts(self) -> dict[str, int]:
        return {f"{s}.{c}": len(v) for (s, c), v in self.collections.items()}

    @property
    def lock(self) -> threading.RLock:
        return self._lock
