"""Policy engine: customer profiles, pack, policy document, compliance profile, autonomy routing (tech spec 11)."""
from __future__ import annotations

import copy
from typing import Optional

from .store import store
from .util import canonical, sha256

CEILING_RANK = {"assist": 0, "human-in-the-loop": 1, "human-on-the-loop": 2, "autonomous": 3}

PROFILES: dict[str, dict] = {
    "key-account-hotl": {
        "id": "key-account-hotl", "version": "1.2.0", "label": "Key accounts - human on the loop",
        "description": "Distribution company, key accounts: writes within the autonomous thresholds run without approval; "
                       "supervisors monitor the live queue.",
        "autonomyCeiling": "human-on-the-loop", "compliance": "gdpr-baseline@1.0.0", "requesterTone": "warm",
        "thresholds": {"autonomousMaxValue": 20000, "simpleApprovalMaxValue": 100000, "maxPriceVariancePctSimple": 3,
                       "minExtractionConfidence": 0.92},
    },
    "strict-hitl": {
        "id": "strict-hitl", "version": "1.0.0", "label": "Strict - human in the loop",
        "description": "Every write needs an approval (new deployment, shadow period). Status answers stay autonomous.",
        "autonomyCeiling": "human-in-the-loop", "compliance": "gdpr-baseline@1.0.0", "requesterTone": "professional",
        "thresholds": {"autonomousMaxValue": 20000, "simpleApprovalMaxValue": 100000, "maxPriceVariancePctSimple": 3,
                       "minExtractionConfidence": 0.92},
    },
    "occasional-customer": {
        "id": "occasional-customer", "version": "1.1.0", "label": "Occasional customers - stricter limits",
        "description": "Human on the loop with lower limits: autonomous up to 5,000 EUR, no price variance tolerated, "
                       "formal tone.",
        "autonomyCeiling": "human-on-the-loop", "compliance": "gdpr-baseline@1.0.0", "requesterTone": "formal",
        "thresholds": {"autonomousMaxValue": 5000, "simpleApprovalMaxValue": 50000, "maxPriceVariancePctSimple": 0,
                       "minExtractionConfidence": 0.95},
    },
}

PACK = {
    "id": "order-to-cash", "version": "1.0.0",
    "requestTypes": ["sales-order", "order-change", "order-status-query", "claim", "supplier-confirmation",
                     "service-request", "off-topic"],
    "requiredCapabilities": ["party.resolve", "contract.get", "product.search", "inventory.check", "price.get",
                             "credit.get", "order.create"],
    "optionalCapabilities": ["product.find_substitutes", "sourcing.options", "transfer.create", "supplier.quote",
                             "carrier.options", "carrier.book", "carrier.track", "invoice.get", "credit_note.propose",
                             "purchase_order.update", "schedule.slots", "slot.book", "ticket.create"],
    "languages": ["fr", "en", "es"],
}

POLICY_DOCUMENT = {
    "scope": {"company": "company-example", "entity": "FR01"},
    "inherits": "company-example/company.yaml",
    "domains": {
        "order-to-cash": {
            "autonomy": {
                "autonomous": {"maxOrderValue": 20000, "minExtractionConfidence": 0.92, "maxPriceVariancePct": 0,
                               "allowSubstitution": False},
                "simpleApproval": {"maxOrderValue": 100000, "maxPriceVariancePct": 3,
                                   "approverGroup": "adv-fr01@contoso-demo.example"},
                "expertApproval": {"triggers": ["credit_limit_exceeded", "inter_site_transfer", "order_value_above_simple",
                                                "price_variance_above_simple", "credit_note_above_simple"],
                                   "approverGroup": "credit-supply-fr01@contoso-demo.example"},
            },
            "approvalSla": "PT4H",
            "backupApproverGroup": "supervisors-fr01@contoso-demo.example",
            "workingHours": {"timezone": "Europe/Paris", "days": "Mon-Fri", "from": "08:00", "to": "18:00"},
            "replyLanguage": "requester",
            "claims": {"creditNoteSimpleMax": 500},
            "partnerTerms": {"maxSupplierUnitPriceVsList": 1.0, "maxCarrierCostEur": 600, "maxLeadTimeDays": 10},
            "replyDomains": ["*verified-requester*"],
        },
        "procure-to-pay": {"supplierDelay": {"proactiveMessagesNeedApproval": True},
                           "approverGroup": "supply-fr01@contoso-demo.example"},
        "service": {"approverGroup": "service-desk-fr01@contoso-demo.example"},
    },
}
POLICY_VERSION = "company-example/FR01@1.3.0"

COMPLIANCE = {
    "id": "gdpr-baseline", "version": "1.0.0",
    "ceilings": {"autonomyCeiling": "autonomous", "dataResidency": ["francecentral", "swedencentral"],
                 "modelDeployments": ["data-zone-eu"]},
    "requirements": {"explanationStoredForEveryDecision": True, "maskInTraces": ["iban", "personal-phone"],
                     "retentionDays": 365, "replyOnlyToVerifiedRequester": True},
}

BINDINGS = {
    "party.resolve": "crm-sim (REST capability)", "history.get": "crm-sim (REST capability)",
    "contract.get": "erp-sim (REST capability)", "product.search": "erp-sim (REST capability)",
    "product.find_substitutes": "erp-sim (REST capability)", "price.get": "erp-sim (REST capability)",
    "credit.get": "erp-sim (REST capability)", "order.search": "erp-sim (REST capability)",
    "order.create": "erp-sim (REST capability, idempotent)", "order.update": "erp-sim (REST capability, idempotent)",
    "order.cancel": "erp-sim (compensation)", "invoice.get": "erp-sim (REST capability)",
    "credit_note.propose": "erp-sim (draft)", "purchase_order.update": "erp-sim (REST capability, idempotent)",
    "inventory.check": "wms-sim (REST capability)", "sourcing.options": "wms-sim (REST capability)",
    "transfer.create": "wms-sim (REST capability, idempotent)", "ticket.create": "itsm-sim (REST capability)",
    "schedule.slots": "itsm-sim (REST capability)", "slot.book": "itsm-sim (REST capability, idempotent)",
    "supplier.quote": "supplier agent Voltis Industrie (A2A, MCP fallback)",
    "supplier.confirm_po": "supplier agent Voltis Industrie (A2A, MCP fallback)",
    "carrier.options": "carrier agent TransAlp Logistique (A2A, MCP fallback)",
    "carrier.book": "carrier agent TransAlp Logistique (A2A, MCP fallback)",
    "carrier.track": "carrier agent TransAlp Logistique (A2A, MCP fallback)",
    "carrier.pod": "carrier agent TransAlp Logistique (A2A, MCP fallback)",
    "contentsafety.shieldPrompt": "Microsoft Foundry Content Safety (Prompt Shields)",
}

SIMPLE_GROUP = POLICY_DOCUMENT["domains"]["order-to-cash"]["autonomy"]["simpleApproval"]["approverGroup"]
EXPERT_GROUP = POLICY_DOCUMENT["domains"]["order-to-cash"]["autonomy"]["expertApproval"]["approverGroup"]
BACKUP_GROUP = POLICY_DOCUMENT["domains"]["order-to-cash"]["backupApproverGroup"]
APPROVAL_SLA_SECONDS = 4 * 3600
CREDIT_NOTE_SIMPLE_MAX = 500
PARTNER_TERMS = POLICY_DOCUMENT["domains"]["order-to-cash"]["partnerTerms"]


def profile(profile_id: Optional[str]) -> dict:
    return PROFILES.get(profile_id or "", PROFILES["key-account-hotl"])


def effective_ceiling(prof: dict) -> str:
    """Stricter of the customer profile and the compliance profile ceilings."""
    a = prof["autonomyCeiling"]
    b = COMPLIANCE["ceilings"]["autonomyCeiling"]
    return a if CEILING_RANK[a] <= CEILING_RANK[b] else b


def resolve(profile_id: Optional[str]) -> dict:
    """Resolve global -> profile -> company -> entity policy, capped by ceiling and compliance (diagram 10)."""
    prof = profile(profile_id)
    otc = copy.deepcopy(POLICY_DOCUMENT["domains"]["order-to-cash"])
    th = prof["thresholds"]
    otc["autonomy"]["autonomous"]["maxOrderValue"] = min(otc["autonomy"]["autonomous"]["maxOrderValue"], th["autonomousMaxValue"])
    otc["autonomy"]["autonomous"]["minExtractionConfidence"] = max(otc["autonomy"]["autonomous"]["minExtractionConfidence"],
                                                                   th["minExtractionConfidence"])
    otc["autonomy"]["simpleApproval"]["maxOrderValue"] = min(otc["autonomy"]["simpleApproval"]["maxOrderValue"],
                                                             th["simpleApprovalMaxValue"])
    otc["autonomy"]["simpleApproval"]["maxPriceVariancePct"] = min(otc["autonomy"]["simpleApproval"]["maxPriceVariancePct"],
                                                                   th["maxPriceVariancePctSimple"])
    resolved = {"profile": f"{prof['id']}@{prof['version']}", "pack": f"{PACK['id']}@{PACK['version']}",
                "policy": POLICY_VERSION, "compliance": f"{COMPLIANCE['id']}@{COMPLIANCE['version']}",
                "ceiling": effective_ceiling(prof), "orderToCash": otc, "tone": prof["requesterTone"]}
    resolved["hash"] = "sha256:" + sha256(canonical(resolved))[:16]
    return resolved


def policy_hash() -> str:
    return "sha256:" + sha256(canonical({"policy": POLICY_DOCUMENT, "pack": PACK, "compliance": COMPLIANCE}))[:16]


def versions(profile_id: Optional[str]) -> dict:
    prof = profile(profile_id)
    return {"profileVersion": f"{prof['id']}@{prof['version']}", "packVersion": f"{PACK['id']}@{PACK['version']}",
            "policyVersion": POLICY_VERSION, "policyHash": resolve(profile_id)["hash"]}


LEVEL_RANK = {"autonomous": 0, "simple-approval": 1, "expert-approval": 2, "escalation": 3}


def route(req, proposal_option=None) -> tuple[str, list[str], Optional[str]]:
    """Deterministic autonomy routing. Returns (level, reasons, approverGroup)."""
    pol = resolve(req.profile_id)
    otc = pol["orderToCash"]
    auto = otc["autonomy"]["autonomous"]
    simple = otc["autonomy"]["simpleApproval"]
    ceiling = pol["ceiling"]
    reasons: list[str] = []
    findings = req.findings
    types = {f.type for f in findings}
    has_write = (req.process_pattern != "inform")
    option = proposal_option or (req.proposal.selected if req.proposal else None)
    plan = option._plan if option is not None else {}

    # D1 unsafe content or unknown requester -> escalate
    if "safety" in types:
        return "escalation", ["FR-36: unsafe content detected (injection or malicious attachment); escalate, no write"], BACKUP_GROUP
    if "unverified_requester" in types or not req.requester.verified:
        return "escalation", ["BR-01: requester not identified from a verified address in the master; escalate, no data disclosed"], BACKUP_GROUP
    if req.process_pattern == "inform" and any(f.type == "order_status" and f.data.get("notOwnOrder") for f in findings):
        return "escalation", ["BR-10: requested order does not belong to the verified requester"], BACKUP_GROUP
    # D0 assist ceiling -> draft only
    if ceiling == "assist" and has_write:
        return "escalation", ["Autonomy ceiling 'assist': agents prepare drafts, a human executes"], SIMPLE_GROUP

    level = "autonomous"

    def bump(new_level: str, reason: str) -> None:
        nonlocal level
        reasons.append(reason)
        if LEVEL_RANK[new_level] > LEVEL_RANK[level]:
            level = new_level

    value = req.value or 0.0
    # D2 hard rules
    for f in findings:
        if f.type == "credit_limit":
            bump("expert-approval", f"BR-06: {f.message}; credit manager decision required, agents never release a block")
    if plan.get("transfers"):
        bump("expert-approval", "BR-08: inter-site transfer in the selected option requires expert approval")
    if has_write and value > simple["maxOrderValue"] and req.request_type in ("sales-order", "order-change"):
        bump("expert-approval", f"BR-05: order value {value:,.0f} EUR above simple approval limit {simple['maxOrderValue']:,.0f} EUR")
    for f in findings:
        if f.type == "price_variance":
            pct = abs(float(f.data.get("variancePct", 0)))
            if pct > simple["maxPriceVariancePct"]:
                bump("expert-approval", f"BR-04: price variance {f.data.get('variancePct'):+.1f}% on line {f.line_no} above "
                                        f"{simple['maxPriceVariancePct']}% simple approval tolerance")
            else:
                bump("simple-approval", f"BR-04: price variance {f.data.get('variancePct'):+.1f}% on line {f.line_no} above "
                                        f"autonomous tolerance {auto['maxPriceVariancePct']}%")
    credit_note = plan.get("creditNote")
    if credit_note is not None:
        if credit_note > CREDIT_NOTE_SIMPLE_MAX:
            bump("expert-approval", f"BR-11: credit note {credit_note:.2f} EUR above {CREDIT_NOTE_SIMPLE_MAX} EUR")
        else:
            bump("simple-approval", f"BR-11: credit note {credit_note:.2f} EUR requires simple approval (≤ {CREDIT_NOTE_SIMPLE_MAX} EUR)")
    # simple-approval triggers
    for f in findings:
        if f.type == "discontinued_item":
            bump("simple-approval", f"BR-07: line {f.line_no} discontinued, successor proposed; substitution needs approval")
        elif f.type == "reference_mismatch":
            bump("simple-approval", f"FR-06: reference/description mismatch on line {f.line_no}")
        elif f.type == "packaging_unit":
            bump("simple-approval", f"BR-03: quantity on line {f.line_no} rounded to the packaging unit, approval required")
        elif f.type == "supplier_delay":
            bump("simple-approval", "BR-12: supplier delay affects confirmed customer orders; proactive messages sent only after approval")
    if plan.get("substitution") and not plan.get("autoSubstitutionAllowed"):
        bump("simple-approval", "BR-07: substitution proposed; contract does not allow automatic substitution")
    if plan.get("changeAfterPicking"):
        bump("simple-approval", "BR-09: order change after picking started requires approval")
    if any(p.within_policy is False for p in req.partner_exchanges):
        bump("simple-approval", "BR-13: partner terms outside policy limits")
    low_conf = [l for l in req.lines if l.confidence < auto["minExtractionConfidence"]]
    if low_conf and has_write:
        bump("simple-approval", f"Extraction confidence below {auto['minExtractionConfidence']} on {len(low_conf)} line(s)")
    if has_write and value > auto["maxOrderValue"] and req.request_type in ("sales-order", "order-change") \
            and value <= simple["maxOrderValue"]:
        bump("simple-approval", f"BR-05: order value {value:,.0f} EUR above autonomous limit {auto['maxOrderValue']:,.0f} EUR")
    # Ceiling and pause
    if level == "autonomous":
        paused = store.settings.autonomy_paused.get(req.request_type, False)
        if paused:
            bump("simple-approval", f"FR-40: autonomous execution paused for '{req.request_type}' by the workstream owner")
        elif ceiling == "human-in-the-loop" and has_write:
            bump("simple-approval", "Autonomy ceiling human-in-the-loop: every write needs an approval")
    if level == "autonomous":
        if req.process_pattern == "inform":
            reasons.append("Inform pattern: grounded answer, no write in any system; verified requester (BR-10)")
        else:
            reasons.append(f"Within autonomous limits (value {value:,.0f} EUR ≤ {auto['maxOrderValue']:,.0f} EUR, "
                           f"prices compliant, stock available, verified requester); ceiling {ceiling}")
    group = None
    if level == "simple-approval":
        group = SIMPLE_GROUP
        if req.workstream == "procure-to-pay":
            group = POLICY_DOCUMENT["domains"]["procure-to-pay"]["approverGroup"]
        elif req.workstream == "service":
            group = POLICY_DOCUMENT["domains"]["service"]["approverGroup"]
    elif level == "expert-approval":
        group = EXPERT_GROUP
    return level, reasons, group


def config_payload() -> dict:
    return {
        "profiles": list(PROFILES.values()),
        "activeProfile": store.settings.active_profile,
        "pack": PACK,
        "policy": {"version": POLICY_VERSION, "hash": policy_hash(), "document": POLICY_DOCUMENT},
        "compliance": COMPLIANCE,
        "bindings": BINDINGS,
    }
