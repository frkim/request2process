"""Claim & evidence agent (UC4, S9): invoice, proof of delivery and contract price evidence, credit note (BR-11)."""
from __future__ import annotations

import re

from .. import capabilities as cap
from ..models import ProposalOption
from ..util import fmt_money
from .common import add_finding
from .extraction import parse_text, SKU_RE

QTY_NEAR_RE = re.compile(r"(\d+)\s+(?:couronnes?|rouleaux|bobines?|pi[eè]ces?|unit[eé]s?|rolls?|reels?|units?|cartons?|x|×)", re.I)


async def run(req, st) -> dict:
    refs = req._ctx.get("refs") or {}
    party_id = req.requester.party_id
    body = req.message.body
    args = {"invoiceId": refs["invoiceIds"][0]} if refs.get("invoiceIds") else {"orderId": (refs.get("orderIds") or [""])[0]}
    inv = await cap.call(req, st, "invoice.get", args)
    invoices = [i for i in inv.get("invoices") or [] if not i.get("partyId") or i.get("partyId") == party_id]
    if not invoices:
        add_finding(req, "missing_data", "high", "claim-evidence", "No invoice of the requester matches the claim", data=args)
        st.outcome = "Invoice not found"
        req._ctx["claim"] = None
        return {}
    invoice = invoices[0]
    order_id = str(invoice.get("orderId") or (refs.get("orderIds") or [""])[0])
    parsed = parse_text(body, "body")
    sku = parsed[0]["ref"] if parsed else None
    if not sku:
        m = SKU_RE.search(body)
        sku = m.group(1) if m else None
    qty = parsed[0]["quantity"] if parsed and parsed[0].get("quantity") else None
    if qty is None:
        m = QTY_NEAR_RE.search(body)
        qty = float(m.group(1)) if m else 1.0
    lines = invoice.get("lines") or []
    line = next((l for l in lines if l.get("sku") == sku), None)
    freight = next((l for l in lines if l.get("relatedSku") == sku), None)
    pod = None
    try:
        pod, _ = await cap.partner(req, st, "carrier", "proof_of_delivery", {"orderId": order_id})
    except cap.CapabilityError as exc:
        if exc.transient:
            raise
    contract_price = None
    if sku and party_id:
        pr = await cap.call(req, st, "price.get", {"partyId": party_id, "skus": [sku]})
        contract_price = next((p.get("contractPrice") for p in pr.get("prices") or [] if p.get("sku") == sku), None)
    unit_price = float(line.get("unitPrice")) if line else (contract_price or 0.0)
    freight_unit = float(freight.get("unitPrice")) if freight else 0.0
    amount = round(qty * (unit_price + freight_unit), 2)
    add_finding(req, "evidence", "low", "claim-evidence",
                f"Invoice {invoice.get('invoiceId')} (order {order_id}): {sku} invoiced {unit_price:.2f} EUR/unit"
                + (f", delivery share {freight_unit:.2f} EUR/unit" if freight else ""),
                data={"invoiceId": invoice.get("invoiceId"), "orderId": order_id, "sku": sku, "invoicedUnitPrice": unit_price,
                      "deliveryShareUnit": freight_unit, "contractPrice": contract_price})
    if pod:
        add_finding(req, "evidence", "low" if pod.get("reservation") else "medium", "claim-evidence",
                    f"Proof of delivery {pod.get('deliveredAt')}, signed by {pod.get('signedBy')}; reservation: "
                    f"{pod.get('reservation') or 'none'}", data=pod)
    else:
        add_finding(req, "evidence", "medium", "claim-evidence", "No proof of delivery available from the carrier",
                    data={"orderId": order_id})
    req._ctx["claim"] = {"invoice": invoice, "orderId": order_id, "sku": sku, "quantity": qty, "unitPrice": unit_price,
                         "freightUnit": freight_unit, "amount": amount, "pod": pod, "contractPrice": contract_price}
    req.value = amount
    st.confidence = 0.95 if pod and pod.get("reservation") else 0.8
    st.outcome = (f"Evidence: invoice {invoice.get('invoiceId')}, POD {'with reservation' if pod and pod.get('reservation') else 'without reservation'}; "
                  f"{qty:g} × {sku} → credit note {fmt_money(amount, 'en')}")
    return {"amount": amount}


def options(req):
    c = req._ctx.get("claim") or {}
    amount = c.get("amount") or 0.0
    reservation = (c.get("pod") or {}).get("reservation")
    sel = ProposalOption(option_id="opt-credit-note", label=f"Credit note {amount:.2f} EUR on {(c.get('invoice') or {}).get('invoiceId')}",
                         kind="credit-note", cost_eur=amount, impact="Credit note drafted in ERP; customer account credited",
                         score=0.9 if reservation else 0.6,
                         details=[f"{c.get('quantity', 0):g} × {c.get('sku')} at {c.get('unitPrice', 0):.2f} EUR",
                                  f"Delivery share {c.get('quantity', 0):g} × {c.get('freightUnit', 0):.2f} EUR",
                                  f"Evidence: POD reservation \"{reservation}\"" if reservation else "Evidence: no reservation on POD"])
    sel._plan = {"creditNote": amount, "invoiceId": (c.get("invoice") or {}).get("invoiceId"),
                 "reason": f"Marchandise endommagée à la livraison: {c.get('quantity', 0):g} × {c.get('sku')} (commande {c.get('orderId')})"}
    alt1 = ProposalOption(option_id="opt-replacement", label="Ship replacement goods free of charge", kind="standard",
                          cost_eur=round((c.get("unitPrice") or 0) * (c.get("quantity") or 0) + 95, 2),
                          impact="Replacement order and new shipment", score=0.55,
                          details=["Free replacement order; damaged goods collected by the carrier"])
    alt1._plan = {"replacement": True}
    alt2 = ProposalOption(option_id="opt-reject", label="Reject the claim with justification", kind="reply-only",
                          impact="Dispute risk", score=0.2 if reservation else 0.5,
                          details=["Only if the evidence does not support the claim"])
    alt2._plan = {"replyOnly": True}
    return sel, [alt1, alt2], f"Delivery claim on order {c.get('orderId')}: credit note {amount:.2f} EUR"
