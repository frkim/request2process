"""Orchestrator agent: consolidates a single explained proposal (FR-13)."""
from __future__ import annotations

from typing import Optional

from ..foundry import foundry, wrap
from ..models import Proposal, ProposalOption
from ..util import fmt_money, fmt_qty, short_id


def data_used(req) -> list[str]:
    seen = []
    for s in req.steps:
        for t in s.tool_calls:
            if t.ok:
                label = f"{t.capability} ({t.route}:{t.target})"
                if label not in seen:
                    seen.append(label)
    return seen


def standard_option(req) -> ProposalOption:
    contract = req._ctx.get("contract") or {}
    site = contract.get("preferredSite") or "LYS"
    dates = [l.promised_date for l in req.lines if l.promised_date]
    delivery = max(dates) if dates else None
    details = [f"Create the order on {site}: {len(req.lines)} line(s), value {fmt_money(req.value, 'en')}"]
    swaps = []
    for f in req.findings:
        if f.type == "price_variance":
            details.append(f"Line {f.line_no}: invoice at contract price {f.data.get('contractPrice'):.2f} EUR instead of "
                           f"requested {f.data.get('requestedPrice'):.2f} EUR")
        if f.type == "discontinued_item" and f.data.get("successorSku"):
            swaps.append({"lineNo": f.line_no, "from": f.data.get("sku"), "to": f.data.get("successorSku")})
            details.append(f"Line {f.line_no}: replace discontinued {f.data.get('sku')} by successor {f.data.get('successorSku')}")
    if delivery:
        details.append(f"Promised delivery {delivery} (single shipment)")
    opt = ProposalOption(option_id="opt-standard", label="Create order as requested at contract conditions" if not swaps
                         else "Create order with contract prices and successor item", kind="standard",
                         cost_eur=0.0, lead_time_days=0, delivery_date=delivery,
                         impact="No impact on other orders (free stock at the preferred site)", score=0.95, details=details,
                         selected=True)
    opt._plan = {"deliveryMode": "single", "transfers": [], "successorSwaps": swaps, "priceSource": "contract"}
    return opt


def fulfil_alternatives(req) -> list[ProposalOption]:
    alts = []
    if any(f.type == "price_variance" for f in req.findings):
        o = ProposalOption(option_id="opt-requested-prices", label="Accept the customer's requested prices", kind="standard",
                           cost_eur=0.0, impact="Prices above contract: invoice dispute risk", score=0.4,
                           details=["Keeps requested prices; customer would be invoiced above contract"])
        o._plan = {"deliveryMode": "single", "transfers": [], "priceSource": "requested"}
        alts.append(o)
    if any(f.type == "discontinued_item" for f in req.findings):
        o = ProposalOption(option_id="opt-drop-discontinued", label="Remove the discontinued line and inform the customer",
                           kind="change", impact="Incomplete order for the customer", score=0.45,
                           details=["Discontinued line removed; customer invited to reorder the successor"])
        o._plan = {"deliveryMode": "single", "transfers": [], "dropDiscontinued": True}
        alts.append(o)
    return alts


def deterministic_justification(req, selected: ProposalOption, cited: list[str]) -> str:
    parts = [f"Selected '{selected.label}'"]
    fmap = {f.finding_id: f for f in req.findings}
    if cited:
        parts.append("because of " + "; ".join(f"{fid} ({fmap[fid].type}: {fmap[fid].message})" for fid in cited if fid in fmap))
    else:
        parts.append("all checks passed (verified requester, contract prices, stock available, credit sufficient)")
    if selected.delivery_date:
        parts.append(f"delivery {selected.delivery_date}, cost {selected.cost_eur:.2f} EUR, lead time {selected.lead_time_days} day(s)")
    if selected.kind == "split-delivery":
        parts.append("fastest first delivery: available lines leave with the transferred quantity, the supplier remainder follows")
    return ". ".join(parts) + "."


async def phrase(req, st, selected: ProposalOption, alternatives: list[ProposalOption], deterministic: str) -> str:
    if not foundry.agent_available("orchestrator"):
        return deterministic
    facts = {"selected": selected.dump(), "alternatives": [a.dump() for a in alternatives],
             "findings": [{"id": f.finding_id, "type": f.type, "message": f.message} for f in req.findings]}
    res = await foundry.agent_text("orchestrator", "justify", {"facts": facts}, req.correlation_id, tier="standard",
                                   system="You are the orchestrator of an order management agent team. Write a "
                                   "concise justification (max 70 words, English) of the selected option for an approver. "
                                   "Cite finding ids in brackets. Only use the facts provided.",
                                   user="Facts:\n" + wrap(str(facts)[:6000]), max_tokens=200)
    if res.ok and res.text.strip() and len(res.text) < 1500:
        st.model, st.model_tier = res.model, "standard"
        st.cost_eur += res.cost_eur
        return res.text.strip()
    return deterministic


async def build(req, st, selected: ProposalOption, alternatives: list[ProposalOption], summary: str,
                confidence: float = 0.9, cited_types: Optional[set] = None, edit_instruction: Optional[str] = None) -> Proposal:
    selected.selected = True
    for a in alternatives:
        a.selected = False
    relevant = cited_types or {"price_variance", "credit_limit", "stock_shortfall", "discontinued_item", "reference_mismatch",
                               "packaging_unit", "evidence", "order_status", "supplier_delay", "missing_data"}
    cited = [f.finding_id for f in req.findings if f.type in relevant]
    det = deterministic_justification(req, selected, cited)
    justification = await phrase(req, st, selected, alternatives, det) if st is not None else det
    version = (req.proposal.version + 1) if req.proposal else 1
    prop = Proposal(proposal_id=f"P-{req.request_id[-6:]}-{version}-{short_id()[:4]}", version=version, summary=summary,
                    selected=selected, alternatives=alternatives, confidence=round(confidence, 2),
                    justification=justification, cited_findings=cited, data_used=data_used(req), total_value=req.value,
                    edit_instruction=edit_instruction)
    return prop


def fulfil_summary(req, selected: ProposalOption) -> str:
    who = req.requester.name or req.requester.address
    return (f"{who}: {len(req.lines)} line(s), {fmt_money(req.value, 'en')} — {selected.label}"
            + (f", delivery {selected.delivery_date}" if selected.delivery_date else ""))


_ = fmt_qty
