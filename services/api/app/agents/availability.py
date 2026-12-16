"""Availability & substitution agent: stock by site, declared-compatible substitutes only (BR-07)."""
from __future__ import annotations

from .. import capabilities as cap
from ..util import fmt_qty
from .common import add_finding


async def run(req, st) -> dict:
    contract = req._ctx.get("contract") or {}
    site = contract.get("preferredSite") or "LYS"
    lines = [l for l in req.lines if l.resolved_sku and l.quantity]
    if not lines:
        st.outcome = "No line to check"
        st.confidence = 0.5
        return {"shortfalls": []}
    def check_sku(l):
        # a discontinued item is replaced by its successor: check the successor's stock instead
        if l._fields.get("status") == "discontinued" and l._fields.get("successor"):
            return l._fields["successor"]
        return l.resolved_sku

    data = await cap.call(req, st, "inventory.check",
                          {"lines": [{"sku": check_sku(l), "quantity": l.quantity} for l in lines], "preferredSite": site})
    by_sku = {}
    for r in data.get("lines") or []:
        by_sku.setdefault(r.get("sku"), r)
    by_sku = {l.resolved_sku: by_sku.get(check_sku(l)) for l in lines}
    shortfalls = []
    for line in lines:
        r = by_sku.get(line.resolved_sku)
        if not r:
            continue
        line.site = r.get("preferredSite") or site
        line.promised_date = r.get("promisedDate")
        line._fields["bySite"] = r.get("bySite") or {}
        short = float(r.get("shortfall") or 0)
        avail = float(r.get("availableAtPreferred") or 0)
        if short <= 0:
            line.availability = "available"
        else:
            line.availability = "partial" if avail > 0 else "unavailable"
            line.status = "needs-approval"
            shortfalls.append({"lineNo": line.line_no, "sku": line.resolved_sku, "requested": line.quantity,
                               "availableAtPreferred": avail, "shortfall": short, "site": line.site,
                               "bySite": r.get("bySite") or {}})
            add_finding(req, "stock_shortfall", "high", "availability-substitution",
                        f"Line {line.line_no} {line.resolved_sku}: {fmt_qty(short, 'en')} of {fmt_qty(line.quantity, 'en')} "
                        f"not available at {line.site} (free stock {fmt_qty(avail, 'en')})",
                        line_no=line.line_no, data=shortfalls[-1])
    substitutes = {}
    targets = [l for l in lines if l.availability in ("partial", "unavailable")]
    for line in targets:
        try:
            sd = await cap.call(req, st, "product.find_substitutes", {"sku": line.resolved_sku})
        except cap.CapabilityError as exc:
            if exc.transient:
                raise
            continue
        subs = [s for s in sd.get("substitutes") or [] if s.get("declaredCompatible")]
        if subs:
            subs.sort(key=lambda s: -(s.get("compatibility") or 0))
            substitutes[line.resolved_sku] = subs
    req._ctx["shortfalls"] = shortfalls
    req._ctx["substitutes"] = substitutes
    # stock of the best substitute at the preferred site
    sub_stock = {}
    sub_lines = []
    for sku, subs in substitutes.items():
        line = next(l for l in lines if l.resolved_sku == sku)
        sub_lines.append({"sku": subs[0]["sku"], "quantity": line.quantity})
    if sub_lines:
        sd = await cap.call(req, st, "inventory.check", {"lines": sub_lines, "preferredSite": site})
        for r in sd.get("lines") or []:
            sub_stock[r.get("sku")] = r
    req._ctx["substituteStock"] = sub_stock
    st.model_tier = "rules"
    st.confidence = 0.98
    ok = sum(1 for l in lines if l.availability == "available")
    st.outcome = (f"{ok}/{len(lines)} line(s) available at {site}; {len(shortfalls)} shortfall(s); "
                  f"{sum(len(v) for v in substitutes.values())} declared-compatible substitute(s)")
    return {"shortfalls": shortfalls}
