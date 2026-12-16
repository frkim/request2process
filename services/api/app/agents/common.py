"""Helpers shared by agents."""
from __future__ import annotations

from typing import Optional

from ..models import Finding, Request
from ..util import short_id

KNOWN_PARTY_ADDRESSES = {
    "C-10021": "commandes@elec-martin.example",
    "C-10045": "achats@batipro.example",
    "C-10078": "appro@installelec-rhone.example",
    "C-10112": "commandes@habitat-energie.example",
    "C-10150": "services.techniques@gh-saintluc.example",
    "C-20003": "pedidos@inst-levante.example",
    "C-30007": "orders@northbridge-fm.example",
    "S-500": "adv@voltis-industrie.example",
}


def add_finding(req: Request, ftype: str, severity: str, raised_by: str, message: str, *, line_no: Optional[int] = None,
                data: Optional[dict] = None, resolution: Optional[str] = None) -> Finding:
    f = Finding(finding_id=f"F-{len(req.findings) + 1:02d}-{short_id()[:4]}", type=ftype, severity=severity,
                raised_by=raised_by, line_no=line_no, message=message, data=data or {}, resolution=resolution)
    req.findings.append(f)
    return f


def order_value(req: Request) -> Optional[float]:
    if not req.lines:
        return None
    total = 0.0
    for line in req.lines:
        price = line.contract_price if line.contract_price is not None else line.requested_price
        if price is None:
            price = line._fields.get("listPrice") or 0.0
        total += price * line.quantity
    return round(total, 2)


def estimate_weight(req: Request) -> float:
    w = 0.0
    for line in req.lines:
        unit = (line.unit or "PCE").upper()
        per = line._fields.get("weightKg")
        w += line.quantity * (float(per) if per else (8.0 if unit == "ROL" else 0.25))
    return round(max(1.0, w), 1)


def estimate_parcels(req: Request) -> int:
    return max(1, min(400, int(estimate_weight(req) // 18) + 1))
