"""Validation agent: deterministic business rules BR-02..BR-06 (no model)."""
from __future__ import annotations

from .. import capabilities as cap
from ..util import fmt_money
from .common import add_finding, order_value


async def run(req, st) -> dict:
    st.model_tier = "rules"
    st.model = None
    party_id = req.requester.party_id
    checks = []
    # BR-02 mandatory data
    missing = []
    for line in req.lines:
        if not line.quantity:
            missing.append((line.line_no, "quantity"))
    for ln, fld in missing:
        add_finding(req, "missing_data", "high", "validation", f"Line {ln}: {fld} is missing (BR-02)", line_no=ln,
                    data={"field": fld})
    if not req.lines:
        add_finding(req, "missing_data", "high", "validation", "No order line could be identified (item, quantity, unit)",
                    data={"field": "lines"})
    checks.append("BR-02 mandatory data")
    # Discontinued items
    for line in req.lines:
        if line._fields.get("status") == "discontinued":
            succ = line._fields.get("successor")
            line.status = "needs-approval"
            line.note = f"Discontinued; successor {succ}" if succ else "Discontinued, no successor"
            add_finding(req, "discontinued_item", "medium", "validation",
                        f"Line {line.line_no}: {line.resolved_sku} is discontinued" + (f", successor {succ} proposed" if succ else ""),
                        line_no=line.line_no, data={"sku": line.resolved_sku, "successorSku": succ})
    # BR-04 contract price
    skus = sorted({l.resolved_sku for l in req.lines if l.resolved_sku})
    prices = {}
    if skus and party_id:
        data = await cap.call(req, st, "price.get", {"partyId": party_id, "skus": skus})
        prices = {p["sku"]: p for p in data.get("prices") or []}
    variances = 0
    for line in req.lines:
        p = prices.get(line.resolved_sku or "")
        if not p:
            continue
        line.contract_price = p.get("contractPrice")
        if line._fields.get("listPrice") is None:
            line._fields["listPrice"] = p.get("listPrice")
        if line.requested_price is not None and line.contract_price:
            var = (line.requested_price - line.contract_price) / line.contract_price * 100
            if abs(var) >= 0.05:
                variances += 1
                amount = round((line.requested_price - line.contract_price) * line.quantity, 2)
                add_finding(req, "price_variance", "medium" if abs(var) <= 3 else "high", "validation",
                            f"Line {line.line_no} {line.resolved_sku}: requested {line.requested_price:.2f} vs contract "
                            f"{line.contract_price:.2f} EUR ({var:+.1f}%, {amount:+.2f} EUR on {line.quantity:g} {line.unit})",
                            line_no=line.line_no,
                            data={"sku": line.resolved_sku, "requestedPrice": line.requested_price,
                                  "contractPrice": line.contract_price, "variancePct": round(var, 1),
                                  "varianceAmount": amount, "quantity": line.quantity})
                line.status = "needs-approval"
    checks.append("BR-04 contract prices")
    req.value = order_value(req)
    checks.append("BR-05 order value")
    # BR-06 credit
    credit = {}
    if party_id and req.value:
        credit = await cap.call(req, st, "credit.get", {"partyId": party_id})
        req._ctx["credit"] = credit
        available = float(credit.get("available") or 0)
        if credit.get("status") == "blocked":
            add_finding(req, "credit_limit", "critical", "validation",
                        f"Customer credit is blocked (exposure {fmt_money(credit.get('exposure'), 'en')} / limit "
                        f"{fmt_money(credit.get('creditLimit'), 'en')})", data={**credit, "orderValue": req.value})
        elif req.value > available:
            add_finding(req, "credit_limit", "high", "validation",
                        f"Order value {fmt_money(req.value, 'en')} exceeds available credit {fmt_money(available, 'en')} "
                        f"(limit {fmt_money(credit.get('creditLimit'), 'en')}, exposure {fmt_money(credit.get('exposure'), 'en')})",
                        data={"creditLimit": credit.get("creditLimit"), "exposure": credit.get("exposure"),
                              "available": available, "orderValue": req.value, "excess": round(req.value - available, 2),
                              "status": credit.get("status")})
    checks.append("BR-06 credit")
    for line in req.lines:
        if line.status == "pending":
            line.status = "ok"
    st.confidence = 1.0
    issues = [f for f in req.findings if f.raised_by in ("validation", "extraction")]
    st.outcome = (f"{len(checks)} rule sets checked; {variances} price variance(s); value {fmt_money(req.value, 'en')}; "
                  f"credit available {fmt_money(credit.get('available'), 'en') if credit else 'n/a'}; "
                  f"{len(issues)} finding(s)")
    return {"variances": variances, "value": req.value}
