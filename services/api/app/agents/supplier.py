"""Supplier confirmation agent (UC5, S11): PO acknowledgement, impacted customer orders, proactive messages (BR-12)."""
from __future__ import annotations

from .. import capabilities as cap
from ..models import ProposalOption
from .common import add_finding


async def run(req, st) -> dict:
    refs = req._ctx.get("refs") or {}
    po_id = (refs.get("poIds") or [None])[0]
    if not po_id:
        add_finding(req, "missing_data", "high", "supplier-confirmation", "No purchase order reference found", data={"field": "poId"})
        req._ctx["supplier"] = None
        return {}
    conf, exch = await cap.partner(req, st, "supplier", "confirm_po", {"poId": po_id})
    exch.accepted_terms = f"{po_id}: {conf.get('quantity')} × {conf.get('sku')} confirmed for {conf.get('confirmedDate')}"
    delay = int(conf.get("delayDays") or 0)
    exch.within_policy = delay <= 3
    # Read-only ERP preview of the confirmed customer orders affected by the new date; proactive messages are
    # drafted now and sent only after approval (BR-12).
    impacted: list[dict] = []
    if conf.get("confirmedDate"):
        try:
            prev = await cap.call(req, st, "purchase_order.impact", {"poId": po_id, "newDate": conf["confirmedDate"]})
            impacted = prev.get("impactedDetails") or []
        except Exception:  # noqa: BLE001 - preview is best effort; execution still returns the impact
            impacted = []
    req._ctx["supplier"] = {"po": conf, "impacted": impacted}
    if delay > 0:
        orders = ", ".join(f"{d['orderId']} ({d.get('customerName')})" for d in impacted) or "none identified yet"
        add_finding(req, "supplier_delay", "high", "supplier-confirmation",
                    f"{po_id} ({conf.get('quantity')} × {conf.get('sku')}) slips by {delay} business day(s): "
                    f"{conf.get('originalDate')} → {conf.get('confirmedDate')}; impacted confirmed customer orders: {orders}",
                    data={**conf, "impactedOrders": [d["orderId"] for d in impacted]})
    st.confidence = 0.96
    st.outcome = f"{po_id} {conf.get('status')} for {conf.get('confirmedDate')} (delay {delay} business day(s))"
    return {"delay": delay}


def options(req):
    s = req._ctx.get("supplier") or {}
    po = s.get("po") or {}
    impacted = s.get("impacted") or []
    who = ", ".join(f"order {d['orderId']} ({d.get('customerName')}, due {d.get('deliveryDate')})" for d in impacted)
    details = [f"Update {po.get('poId')} confirmed date to {po.get('confirmedDate')} (was {po.get('originalDate')})",
               (f"Proactive messages drafted for {who}; sent only after approval (BR-12)" if impacted else
                f"Customer orders pegged to {po.get('poId')} are identified by the ERP on update; proactive messages to "
                "their customers are sent only after approval (BR-12)")]
    sel = ProposalOption(option_id="opt-po-update", label=f"Update {po.get('poId')} and inform the impacted customers",
                         kind="po-update", delivery_date=po.get("confirmedDate"), lead_time_days=int(po.get("delayDays") or 0),
                         impact=(f"{len(impacted)} confirmed customer order(s) delayed by {po.get('delayDays')} business day(s)"
                                 if impacted else
                                 f"Customer orders supplied by {po.get('poId')} delayed by {po.get('delayDays')} business day(s)"),
                         score=0.88, details=details)
    sel._plan = {"poUpdate": {"poId": po.get("poId"), "newDate": po.get("confirmedDate"), "quantity": po.get("quantity")},
                 "notify": []}
    alt = ProposalOption(option_id="opt-po-silent", label="Update the purchase order only (no customer message)",
                         kind="po-update", delivery_date=po.get("confirmedDate"), impact="Customers discover the delay late",
                         score=0.4, details=details[:1])
    alt._plan = {"poUpdate": {"poId": po.get("poId"), "newDate": po.get("confirmedDate"), "quantity": po.get("quantity")},
                 "notify": []}
    alt2 = ProposalOption(option_id="opt-resource", label="Escalate to supply: source from another supplier or site",
                          kind="escalation", impact="Manual sourcing", score=0.5, details=["Buyer looks for alternative supply"])
    alt2._plan = {"replyOnly": True}
    return sel, [alt, alt2], f"Supplier delay on {po.get('poId')}: +{po.get('delayDays')} business day(s)"
