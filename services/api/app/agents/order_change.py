"""Order change agent (UC2, S10): change feasibility against ERP and warehouse status (BR-09)."""
from __future__ import annotations

from .. import capabilities as cap
from ..models import ProposalOption
from .common import add_finding


async def run(req, st) -> dict:
    refs = req._ctx.get("refs") or {}
    party_id = req.requester.party_id
    oid = (refs.get("orderIds") or [None])[0]
    if not oid:
        add_finding(req, "missing_data", "high", "order-change", "The order to change is not identified", data={"field": "orderId"})
        st.outcome = "No order reference"
        req._ctx["change"] = None
        return {}
    data = await cap.call(req, st, "order.search", {"partyId": party_id, "orderId": oid})
    order = next((o for o in data.get("orders") or [] if str(o.get("orderId")) == str(oid)), None)
    if order is None:
        add_finding(req, "order_status", "high", "order-change", f"Order {oid} not found for {party_id} (BR-10)",
                    data={"orderId": oid, "notOwnOrder": True})
        req._ctx["change"] = None
        st.outcome = f"Order {oid} not found"
        return {}
    status = order.get("status")
    skus = sorted({l.resolved_sku for l in req.lines if l.resolved_sku})
    if skus and party_id:
        pr = await cap.call(req, st, "price.get", {"partyId": party_id, "skus": skus})
        prices = {p["sku"]: p.get("contractPrice") for p in pr.get("prices") or []}
        for l in req.lines:
            l.contract_price = prices.get(l.resolved_sku or "", l.contract_price)
    add_lines = [{"sku": l.resolved_sku, "quantity": l.quantity, "unitPrice": l.contract_price} for l in req.lines if l.resolved_sku]
    existing = {l.get("sku"): l for l in order.get("lines") or []}
    line_changes = [{"sku": a["sku"], "quantity": a["quantity"] + float((existing.get(a["sku"]) or {}).get("quantity") or 0),
                     **({"unitPrice": a["unitPrice"]} if a["sku"] not in existing and a.get("unitPrice") is not None else {})}
                    for a in add_lines]
    dates = sorted(d for d in refs.get("dates") or [] if d >= (order.get("date") or ""))
    new_date = dates[-1] if dates else None
    changes = {}
    if add_lines:
        changes["lines"] = line_changes
    if new_date and new_date != order.get("deliveryDate"):
        changes["deliveryDate"] = new_date
    phase = "before-picking" if status in ("created", "confirmed", "open") else \
        "after-picking" if status in ("picking", "packed") else "after-shipment"
    req._ctx["change"] = {"order": order, "changes": changes, "phase": phase}
    req.value = sum((l.get("unitPrice") or 0) * l["quantity"] for l in add_lines) or order.get("value")
    sev = "low" if phase == "before-picking" else "medium" if phase == "after-picking" else "high"
    add_finding(req, "order_status", sev, "order-change",
                f"Order {oid} is '{status}' ({phase.replace('-', ' ')}): "
                + ("change allowed autonomously" if phase == "before-picking" else
                   "change after picking started requires approval (BR-09)" if phase == "after-picking" else
                   "already shipped: change becomes a return or claim (BR-09)"),
                data={"orderId": oid, "status": status, "phase": phase, "changes": changes})
    st.confidence = 0.95
    st.outcome = f"Order {oid} status {status} → {phase}; {len(add_lines)} line(s) to add" + (f", new date {new_date}" if new_date else "")
    return {"phase": phase}


def options(req):
    c = req._ctx.get("change") or {}
    order = c.get("order") or {}
    oid = order.get("orderId")
    changes = c.get("changes") or {}
    phase = c.get("phase")
    details = [f"Add {l['quantity']:g} × {l['sku']}" for l in changes.get("addLines", [])]
    if changes.get("deliveryDate"):
        details.append(f"Move delivery from {order.get('deliveryDate')} to {changes['deliveryDate']}")
    if phase == "after-shipment":
        sel = ProposalOption(option_id="opt-escalate", label="Handle as a return / claim", kind="escalation",
                             impact="Order already shipped", score=0.6, details=["Order shipped: change not possible"])
        sel._plan = {"replyOnly": True}
        return sel, [], f"Change on shipped order {oid}"
    sel = ProposalOption(option_id="opt-update", label=f"Update order {oid} (warehouse re-picks)", kind="change",
                         delivery_date=changes.get("deliveryDate") or order.get("deliveryDate"),
                         impact="Picking in progress at " + str(order.get("site")) + ": picker re-sequenced" if phase == "after-picking"
                         else "No impact", score=0.82, details=details)
    sel._plan = {"orderUpdate": {"orderId": oid, "changes": changes}, "changeAfterPicking": phase == "after-picking"}
    alt = ProposalOption(option_id="opt-complementary", label="Keep order as is, create a complementary order", kind="standard",
                         delivery_date=changes.get("deliveryDate"), impact="Second shipment, picking not disturbed", score=0.7,
                         details=["Order " + str(oid) + " ships unchanged"] + [f"New order: {d}" for d in details if d.startswith("Add")])
    alt._plan = {"complementary": {"lines": changes.get("addLines", []), "deliveryDate": changes.get("deliveryDate")},
                 "changeAfterPicking": False}
    alt2 = ProposalOption(option_id="opt-decline", label="Decline the change (picking started)", kind="reply-only",
                          impact="Customer dissatisfaction", score=0.3, details=["Inform the customer that the order already left picking"])
    alt2._plan = {"replyOnly": True}
    return sel, [alt, alt2], f"Change of order {oid} ({order.get('status')}): " + "; ".join(details)
