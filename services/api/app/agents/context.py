"""Context agent: identifies the requester from the VERIFIED sender address only (BR-01, FR-05)."""
from __future__ import annotations

from .. import capabilities as cap
from .common import add_finding

REQUESTER_TYPES = {"business-customer", "supplier", "employee", "partner-agent"}


async def run(req, st) -> dict:
    address = (req.message.from_ or "").strip().lower()
    try:
        party = await cap.call(req, st, "party.resolve", {"address": address})
    except cap.CapabilityError as exc:
        if exc.transient:
            raise
        party = None
    if not party:
        req.requester.verified = False
        req.requester.type = "unknown"
        req.requester.party_id = None
        display = req.message.display_name or ""
        hint = f" although the display name reads \"{display}\"" if display else ""
        add_finding(req, "unverified_requester", "critical" if display else "high", "context",
                    f"Sender address {address} is not in the customer or supplier master{hint}; "
                    "no system-of-record data disclosed (BR-01)",
                    data={"address": address, "displayName": display, "lookup": "party.resolve by verified address"})
        st.confidence = 0.99
        st.outcome = f"Unknown sender {address} — escalation required, nothing disclosed"
        return {"verified": False}
    req.requester.verified = bool(party.get("verified", True))
    req.requester.party_id = party.get("partyId")
    req.requester.name = party.get("name") or req.requester.name
    rtype = party.get("type") or "business-customer"
    req.requester.type = rtype if rtype in REQUESTER_TYPES else "business-customer"
    req.entity = party.get("entity") or req.entity
    if party.get("language") in ("fr", "en", "es") and req.language != party.get("language"):
        req._ctx["partyLanguage"] = party.get("language")
    req._ctx["party"] = party
    contract = {}
    history = {}
    try:
        contract = await cap.call(req, st, "contract.get", {"partyId": party["partyId"]})
    except cap.CapabilityError as exc:
        if exc.transient:
            raise
    try:
        history = await cap.call(req, st, "history.get", {"partyId": party["partyId"]})
    except cap.CapabilityError as exc:
        if exc.transient:
            raise
    req._ctx["contract"] = contract
    req._ctx["history"] = history
    tier = contract.get("tier") or party.get("segment") or "standard"
    req._ctx["tier"] = tier
    st.confidence = 1.0
    st.outcome = (f"{party.get('partyId')} {party.get('name')} ({req.requester.type}, entity {req.entity}, tier {tier}); "
                  f"contract {contract.get('contractId', '-')}, preferred site {contract.get('preferredSite', '-')}, "
                  f"{len(history.get('orders') or [])} past order(s)")
    return {"verified": True, "partyId": party.get("partyId")}
