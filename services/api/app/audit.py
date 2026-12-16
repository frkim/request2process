"""Tamper-evident audit trail (FR-19): hash chain over canonical JSON records."""
from __future__ import annotations

from typing import Any, Optional

from .models import AuditRecord
from .util import canonical, jsonable, now_iso, sha256

GENESIS = "0" * 64


def record_hash(record: AuditRecord) -> str:
    body = record.dump()
    body.pop("hash", None)
    return sha256(record.prev_hash + canonical(body))


class AuditLog:
    def __init__(self) -> None:
        self.records: list[AuditRecord] = []

    def reset(self) -> None:
        self.records = []

    def append(self, *, actor_type: str, actor_id: str, action: str, detail: str = "", request_id: Optional[str] = None,
               reason: Optional[str] = None, inputs: Optional[dict[str, Any]] = None, at: Optional[str] = None) -> AuditRecord:
        prev = self.records[-1].hash if self.records else GENESIS
        rec = AuditRecord(seq=len(self.records) + 1, at=at or now_iso(), request_id=request_id, actor_type=actor_type,
                          actor_id=actor_id, action=action, detail=detail, reason=reason,
                          inputs=jsonable(inputs) if inputs is not None else None, prev_hash=prev)
        rec.hash = record_hash(rec)
        self.records.append(rec)
        return rec

    def verify(self) -> bool:
        prev = GENESIS
        for i, rec in enumerate(self.records):
            if rec.seq != i + 1 or rec.prev_hash != prev or record_hash(rec) != rec.hash:
                return False
            prev = rec.hash
        return True

    def query(self, request_id: Optional[str] = None, limit: int = 300) -> list[AuditRecord]:
        items = self.records if request_id is None else [r for r in self.records if r.request_id == request_id]
        return list(reversed(items))[:limit]


audit = AuditLog()
