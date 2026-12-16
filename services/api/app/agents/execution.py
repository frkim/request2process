"""Execution agent: the ONLY writer. Idempotent writes with checkpoints and compensation."""
from __future__ import annotations

from .. import capabilities as cap
from ..models import Outcome, SorReference


class PermanentFailure(Exception):
    pass


async def _write(req, st, key: str, capability: str, args: dict, *, partner: tuple[str, str] | None = None) -> dict:
    """Checkpointed write: a completed write is never redone (retry resumes after it)."""
    if key in req._writes:
        return req._writes[key]
    if partner:
        data, _ = await cap.partner(req, st, partner[0], partner[1], args, write=True, key_suffix=key)
    else:
        data = await cap.call(req, st, capability, args, write=True, key_suffix=key)
    req._writes[key] = data
    return data


def _sor(req, system: str, typ: str, ident) -> None:
    if req.outcome is None:
        req.outcome = Outcome()
    if not any(r.system == system and r.id == str(ident) for r in req.outcome.sor_references):
        req.outcome.sor_references.append(SorReference(system=system, type=typ, id=str(ident)))


def order_lines(req, plan: dict) -> list[dict]:
    swaps = {s["lineNo"]: s for s in plan.get("successorSwaps") or []}
    subst = plan.get("substitution")
    split = plan.get("split")
    out = []
    for line in req.lines:
        if not line.resolved_sku or not line.quantity:
            continue
        if plan.get("dropDiscontinued") and line._fields.get("status") == "discontinued":
            line.status = "rejected"
            line.note = "Removed (discontinued)"
            continue
        sku = line.resolved_sku
        price = line.contract_price if plan.get("priceSource", "contract") == "contract" or line.requested_price is None \
            else line.requested_price
        if price is None:
            price = line.requested_price or line._fields.get("listPrice") or 0.0
        promised = plan.get("singleDate") or line.promised_date
        site = line.site
        if line.line_no in swaps:
            sku = swaps[line.line_no]["to"]
            price = None  # the ERP applies the successor's contract price
            line.status = "substituted"
            line.note = f"Replaced by successor {sku}"
        if subst and subst.get("lineNo") == line.line_no:
            sku = subst["to"]
            price = round((price or 0) + float(subst.get("priceDelta") or 0), 2)
            promised = (plan.get("carrierOption") or {}).get("deliveryDate") or promised
            line.status = "substituted"
            line.note = f"Substituted by {sku} (declared compatible)"
            line.availability = "available"
        if split and plan.get("lineNo") == line.line_no:
            now_q, later_q = float(split["now"]), float(split["later"])
            if now_q > 0:
                out.append({"sku": sku, "quantity": now_q, "unitPrice": price, "site": site, "promisedDate": split["firstDate"]})
            if later_q > 0:
                out.append({"sku": sku, "quantity": later_q, "unitPrice": price, "site": site, "promisedDate": split["laterDate"]})
            line.status = "split"
            line.promised_date = split["laterDate"]
            line.note = f"{now_q:g} on {split['firstDate']} (incl. transfer), {later_q:g} from supplier on {split['laterDate']}"
            line.changed_by_step = "execution"
            continue
        if plan.get("transfers") and plan.get("lineNo") == line.line_no:
            line.status = "reallocated"
            line.note = "Transfer + supplier quantity, single shipment"
        elif line.status in ("pending", "ok", "needs-approval"):
            line.status = "confirmed"
        if plan.get("singleDate"):
            line.promised_date = plan["singleDate"]
        line.changed_by_step = "execution"
        line._fields["orderedSku"] = sku
        out.append({"sku": sku, "quantity": line.quantity, "unitPrice": price, "site": site, "promisedDate": promised})
    return out


async def run(req, st) -> dict:
    plan = (req.proposal.selected._plan if req.proposal else {}) or {}
    rid = req.request_id
    refs = req._ctx.get("refs") or {}
    client_ref = refs.get("clientReference") or rid
    if req.outcome is None:
        req.outcome = Outcome()
    if plan.get("replyOnly") or req.process_pattern == "inform":
        st.outcome = "No write required (reply only)"
        st.confidence = 1.0
        return {"writes": 0}
    writes = 0
    if plan.get("poUpdate"):
        pu = plan["poUpdate"]
        data = await _write(req, st, "po-update", "purchase_order.update",
                            {"poId": pu["poId"], "newDate": pu["newDate"], "requestId": rid})
        _sor(req, "erp", "purchase-order", pu["poId"])
        req.sor_reference = f"ERP {pu['poId']}"
        if req.proposal.selected.option_id == "opt-po-update":
            details = data.get("impactedDetails") or [{"orderId": str(o), "partyId": None} for o in data.get("impactedOrders") or []]
            plan["notify"] = [{"orderId": str(d["orderId"]), "partyId": d.get("partyId"), "customerName": d.get("customerName"),
                               "deliveryDate": d.get("deliveryDate")} for d in details]
        req._ctx["poImpacted"] = data.get("impactedOrders") or []
        st.outcome = f"{pu['poId']} updated to {pu['newDate']}; impacted orders {', '.join(map(str, data.get('impactedOrders') or [])) or '-'}"
        return {"writes": 1}
    if plan.get("creditNote") is not None:
        data = await _write(req, st, "credit-note", "credit_note.propose",
                            {"invoiceId": plan["invoiceId"], "amount": plan["creditNote"], "reason": plan.get("reason") or "",
                             "requestId": rid})
        _sor(req, "erp", "credit-note", data.get("creditNoteId"))
        req.sor_reference = f"ERP credit note {data.get('creditNoteId')}"
        st.outcome = f"Credit note {data.get('creditNoteId')} ({plan['creditNote']:.2f} EUR) drafted"
        return {"writes": 1}
    if plan.get("slot"):
        slot = plan["slot"]
        b = await _write(req, st, "slot-book", "slot.book", {"slotId": slot.get("slotId"), "partyId": req.requester.party_id,
                                                              "requestId": rid})
        _sor(req, "itsm", "booking", b.get("bookingId") or slot.get("slotId"))
        t = await _write(req, st, "ticket", "ticket.create",
                         {"title": f"{plan.get('serviceType')} — {req.requester.name}",
                          "description": f"{req.message.subject}\nContract {plan.get('contractId')}; slot {slot.get('start')} "
                                         f"with {slot.get('technician')}", "requestId": rid, "category": "field-service"})
        _sor(req, "itsm", "ticket", t.get("ticketId"))
        req.sor_reference = f"ITSM ticket {t.get('ticketId')}"
        req._ctx["booking"] = {**b, "slot": slot, "ticketId": t.get("ticketId")}
        st.outcome = f"Slot {slot.get('slotId')} booked ({b.get('bookingId')}), ticket {t.get('ticketId')}"
        return {"writes": 2}
    if plan.get("orderUpdate"):
        ou = plan["orderUpdate"]
        data = await _write(req, st, "order-update", "order.update", {"orderId": ou["orderId"], "changes": ou["changes"],
                                                                     "requestId": rid})
        _sor(req, "erp", "sales-order", ou["orderId"])
        req.sor_reference = f"ERP order {ou['orderId']}"
        for line in req.lines:
            line.status = "confirmed"
            line.changed_by_step = "execution"
        st.outcome = f"Order {ou['orderId']} updated ({data.get('status')})"
        return {"writes": 1}
    lines = plan.get("complementary", {}).get("lines") if plan.get("complementary") else order_lines(req, plan)
    for i, tr in enumerate(plan.get("transfers") or []):
        data = await _write(req, st, f"transfer-{i}", "transfer.create",
                            {"sku": tr["sku"], "quantity": tr["quantity"], "fromSite": tr["fromSite"], "toSite": tr["toSite"],
                             "clientReference": f"{client_ref}-TR{i + 1}", "requestId": rid})
        _sor(req, "wms", "transfer", data.get("transferId"))
        writes += 1
    if not lines:
        raise PermanentFailure("No line to order")
    order = await _write(req, st, "order", "order.create",
                         {"partyId": req.requester.party_id, "lines": lines, "clientReference": client_ref,
                          "deliveryMode": plan.get("deliveryMode", "single"), "requestId": rid})
    writes += 1
    order_id = order.get("orderId")
    _sor(req, "erp", "sales-order", order_id)
    req.sor_reference = f"ERP order {order_id}"
    if order.get("value"):
        req.value = order.get("value")
    copt = plan.get("carrierOption")
    if copt and copt.get("optionId"):
        try:
            bk = await _write(req, st, "carrier-book", "carrier.book",
                              {"optionId": copt["optionId"], "requestId": rid, "orderId": str(order_id),
                               "clientReference": f"{rid}-book"}, partner=("carrier", "book"))
            _sor(req, "carrier", "booking", bk.get("bookingId"))
            req._ctx["booking"] = bk
            writes += 1
        except cap.CapabilityError as exc:
            if exc.transient:
                raise
            # permanent failure after the order was created: compensate
            await _write(req, st, "compensate-order", "order.cancel",
                         {"orderId": order_id, "reason": f"Compensation: carrier booking failed ({exc.code})"})
            raise PermanentFailure(f"Carrier booking failed ({exc.message}); order {order_id} cancelled (compensation)")
    st.outcome = (f"Order {order_id} created ({len(lines)} line(s), {plan.get('deliveryMode', 'single')})"
                  + (f", {len(plan.get('transfers') or [])} transfer(s)" if plan.get("transfers") else "")
                  + (f", carrier booking {req._ctx['booking'].get('bookingId')}" if req._ctx.get("booking") else ""))
    if order.get("replayed"):
        st.outcome += " — idempotent replay, no duplicate"
    return {"writes": writes, "orderId": order_id}
