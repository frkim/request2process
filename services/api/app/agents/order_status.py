"""Order status agent (UC3, S8): inform pattern, grounded answer, no write anywhere (FR-31, BR-10)."""
from __future__ import annotations

from .. import capabilities as cap
from ..models import ProposalOption
from .common import add_finding


async def run(req, st) -> dict:
    refs = req._ctx.get("refs") or {}
    party_id = req.requester.party_id
    order_ids = refs.get("orderIds") or []
    order = None
    if order_ids:
        oid = order_ids[0]
        data = await cap.call(req, st, "order.search", {"partyId": party_id, "orderId": oid})
        orders = [o for o in data.get("orders") or [] if str(o.get("orderId")) == oid]
        order = orders[0] if orders else None
        if order is not None and order.get("partyId") and order.get("partyId") != party_id:
            order = None
        if order is None:
            add_finding(req, "order_status", "high", "order-status",
                        f"Order {oid} not found among the orders of {party_id}; nothing disclosed (BR-10)",
                        data={"orderId": oid, "notOwnOrder": True})
            st.outcome = f"Order {oid} is not an order of the verified requester — escalation"
            st.confidence = 0.97
            return {"found": False}
    else:
        data = await cap.call(req, st, "order.search", {"partyId": party_id})
        orders = sorted(data.get("orders") or [], key=lambda o: o.get("date") or "", reverse=True)
        open_orders = [o for o in orders if o.get("status") not in ("invoiced", "cancelled", "delivered")]
        order = (open_orders or orders or [None])[0]
        if order is None:
            add_finding(req, "missing_data", "medium", "order-status", "No order reference given and no open order found",
                        data={"field": "orderId"})
            st.outcome = "No order found"
            return {"found": False}
    shipments = []
    if order.get("status") in ("shipped", "delivered", "invoiced", "in_transit") or order.get("shipmentIds"):
        try:
            tr, _ = await cap.partner(req, st, "carrier", "track", {"orderId": str(order["orderId"])})
            shipments = tr.get("shipments") or []
        except cap.CapabilityError as exc:
            if exc.transient:
                raise
    sh = shipments[0] if shipments else {}
    events = sh.get("events") or []
    last = events[-1] if events else {}
    status = {"orderId": str(order.get("orderId")), "orderStatus": order.get("status"), "orderDate": order.get("date"),
              "value": order.get("value"), "site": order.get("site"), "deliveryDate": order.get("deliveryDate"),
              "eta": sh.get("eta") or order.get("eta") or order.get("deliveryDate"),
              "trackingNumber": sh.get("trackingNumber") or ((order.get("shipmentIds") or [None])[0]),
              "carrier": sh.get("carrier") or order.get("carrier") or "TransAlp Logistique",
              "carrierStatus": sh.get("status"), "lastEvent": last, "lineCount": len(order.get("lines") or []),
              "clientReference": order.get("clientReference")}
    req._ctx["status"] = status
    add_finding(req, "order_status", "low", "order-status",
                f"Order {status['orderId']}: {status['orderStatus']}; carrier {status['carrierStatus'] or 'n/a'} "
                f"({status['trackingNumber'] or 'no tracking'}), ETA {status['eta']}",
                data=status)
    st.confidence = 0.98
    st.outcome = (f"Order {status['orderId']} {status['orderStatus']}, shipment {status['trackingNumber']} "
                  f"{status['carrierStatus'] or '-'} ETA {status['eta']} — read-only")
    return {"found": True}


def options(req):
    s = req._ctx.get("status") or {}
    opt = ProposalOption(option_id="opt-reply", label="Grounded status answer (no write)", kind="reply-only",
                         delivery_date=s.get("eta"), impact="None — read-only lookup", score=0.97,
                         details=[f"Order {s.get('orderId')}: {s.get('orderStatus')}",
                                  f"Shipment {s.get('trackingNumber')}: {s.get('carrierStatus')}, ETA {s.get('eta')}",
                                  f"Last event: {(s.get('lastEvent') or {}).get('status', '-')} at "
                                  f"{(s.get('lastEvent') or {}).get('location', '-')}"])
    opt._plan = {"replyOnly": True}
    return opt, [], f"Status of order {s.get('orderId')} for {req.requester.name}: {s.get('orderStatus')}, ETA {s.get('eta')}"
