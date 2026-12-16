"""Eligibility & scheduling agent (UC6, S7): contract eligibility, slot proposal."""
from __future__ import annotations

from .. import capabilities as cap
from ..models import ProposalOption
from ..util import norm
from .common import add_finding


def service_type(text: str) -> str:
    t = norm(text)
    if "thermograph" in t:
        return "thermography"
    if any(k in t for k in ("depann", "panne", "corrective", "breakdown", "averia")):
        return "corrective-maintenance"
    if "install" in t:
        return "installation"
    return "preventive-maintenance"


async def run(req, st) -> dict:
    refs = req._ctx.get("refs") or {}
    contract = req._ctx.get("contract") or {}
    stype = service_type(req.message.subject + " " + req.message.body)
    contracts = contract.get("serviceContracts") or []
    wanted = (refs.get("serviceContracts") or [None])[0]
    svc = next((c for c in contracts if (wanted is None or c.get("contractId") == wanted)), None)
    eligible = bool(svc and svc.get("status") == "active" and stype in (svc.get("eligibleServices") or []))
    add_finding(req, "evidence", "low" if eligible else "high", "eligibility-scheduling",
                (f"Contract {svc.get('contractId')} active, covers {stype} ({svc.get('scope')})" if eligible else
                 f"No active service contract covers {stype}" + (f" (requested {wanted})" if wanted else "")),
                data={"serviceType": stype, "contract": svc, "eligible": eligible})
    slots = []
    if eligible:
        data = await cap.call(req, st, "schedule.slots", {"partyId": req.requester.party_id, "serviceType": stype})
        slots = data.get("slots") or []
    req._ctx["schedule"] = {"serviceType": stype, "contract": svc, "eligible": eligible, "slots": slots[:4]}
    st.confidence = 0.95
    st.outcome = f"{stype}: {'eligible' if eligible else 'not eligible'}; {len(slots)} slot(s) available"
    return {"eligible": eligible}


def options(req):
    s = req._ctx.get("schedule") or {}
    slots = s.get("slots") or []
    svc = s.get("contract") or {}
    if not s.get("eligible") or not slots:
        sel = ProposalOption(option_id="opt-escalate", label="No eligible slot: route to the service desk", kind="escalation",
                             impact="Manual scheduling", score=0.5, details=["Contract does not cover the request or no slot"])
        sel._plan = {"replyOnly": True}
        return sel, [], f"Service request ({s.get('serviceType')}) not eligible"
    opts = []
    for i, slot in enumerate(slots[:3]):
        o = ProposalOption(option_id=f"opt-slot-{i + 1}", label=f"Book {slot.get('start', '')[:16].replace('T', ' ')} with {slot.get('technician')}",
                           kind="slot-booking", delivery_date=(slot.get("start") or "")[:10], impact="Technician calendar updated",
                           score=round(0.9 - i * 0.08, 2),
                           details=[f"Slot {slot.get('slotId')}: {slot.get('start')} → {slot.get('end')}",
                                    f"Covered by {svc.get('contractId')} ({s.get('serviceType')})",
                                    "Service desk ticket created for the intervention"])
        o._plan = {"slot": slot, "serviceType": s.get("serviceType"), "contractId": svc.get("contractId")}
        opts.append(o)
    return opts[0], opts[1:], f"{s.get('serviceType')} under {svc.get('contractId')}: first slot {slots[0].get('start')}"
