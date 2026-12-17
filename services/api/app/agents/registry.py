"""Agent catalogue (manifests) for the order-to-cash pack and core agents."""
from __future__ import annotations

from ..config import MODELS

AGENTS: list[dict] = [
    {"id": "intake-triage", "name": "Intake & triage", "modelTier": "small", "autonomy": "read_only",
     "role": "Screens incoming content (Prompt Shields + heuristics), classifies the request, detects language and duplicates",
     "tools": ["contentsafety.shieldPrompt"], "manifestVersion": "1.3.0"},
    {"id": "extraction", "name": "Extraction", "modelTier": "multimodal", "autonomy": "read_only",
     "role": "Structures lines (item, quantity, unit, price, date) from body and attachments with per-field confidence",
     "tools": ["product.search"], "manifestVersion": "1.4.1"},
    {"id": "context", "name": "Requester context", "modelTier": "rules", "autonomy": "read_only",
     "role": "Identifies the requester from the verified address and loads contract and history",
     "tools": ["party.resolve", "contract.get", "history.get"], "manifestVersion": "1.1.0"},
    {"id": "validation", "name": "Validation", "modelTier": "rules", "autonomy": "read_only",
     "role": "Deterministic business rules: mandatory data, packaging, contract prices, order value, credit",
     "tools": ["price.get", "credit.get"], "manifestVersion": "1.2.0"},
    {"id": "availability-substitution", "name": "Availability & substitution", "modelTier": "standard", "autonomy": "read_only",
     "role": "Checks stock by site and proposes declared-compatible substitutes",
     "tools": ["inventory.check", "product.find_substitutes"], "manifestVersion": "1.2.0"},
    {"id": "sourcing-reallocation", "name": "Sourcing & reallocation", "modelTier": "standard", "autonomy": "propose_only",
     "role": "Builds transfer, split-delivery and substitution scenarios with supplier and carrier agents (A2A)",
     "tools": ["sourcing.options", "supplier.quote", "carrier.options"], "manifestVersion": "1.1.2"},
    {"id": "orchestrator", "name": "Orchestrator", "modelTier": "standard", "autonomy": "propose_only",
     "role": "Plans the workflow, fans out checks and consolidates a single explained proposal",
     "tools": [], "manifestVersion": "2.0.0"},
    {"id": "policy-engine", "name": "Policy engine", "modelTier": "rules", "autonomy": "read_only",
     "role": "Resolves profile, pack, policy and compliance; routes to an autonomy level with reasons",
     "tools": [], "manifestVersion": "1.0.3"},
    {"id": "business-assistant", "name": "Business assistant", "modelTier": "standard", "autonomy": "propose_only",
     "role": "Carries approvals as Adaptive Cards in Teams, natural-language edits and employee questions",
     "tools": ["teams.adaptiveCard", "requests.query"], "manifestVersion": "1.2.0"},
    {"id": "execution", "name": "Execution", "modelTier": "rules", "autonomy": "write",
     "role": "Only writer: idempotent writes to systems of record with compensation",
     "tools": ["order.create", "order.cancel", "order.update", "transfer.create", "carrier.book", "credit_note.propose",
               "purchase_order.update", "slot.book", "ticket.create"], "manifestVersion": "1.5.0"},
    {"id": "communication", "name": "Communication", "modelTier": "small", "autonomy": "write",
     "role": "Drafts replies and clarification questions in the requester language, sent only to the verified requester",
     "tools": ["mail.send"], "manifestVersion": "1.2.1"},
    {"id": "order-status", "name": "Order status", "modelTier": "small", "autonomy": "read_only",
     "role": "Answers status and delivery questions from order, shipment and carrier data, no write",
     "tools": ["order.search", "carrier.track"], "manifestVersion": "1.0.4"},
    {"id": "claim-evidence", "name": "Claim & evidence", "modelTier": "standard", "autonomy": "propose_only",
     "role": "Gathers invoice, proof of delivery and contract price evidence and proposes a resolution",
     "tools": ["invoice.get", "carrier.pod", "price.get"], "manifestVersion": "0.9.0"},
    {"id": "order-change", "name": "Order change", "modelTier": "standard", "autonomy": "propose_only",
     "role": "Checks whether a change is still possible against ERP and warehouse status (BR-09)",
     "tools": ["order.search"], "manifestVersion": "0.9.1"},
    {"id": "supplier-confirmation", "name": "Supplier confirmation", "modelTier": "small", "autonomy": "propose_only",
     "role": "Reads supplier acknowledgements, finds impacted customer orders and drafts proactive messages",
     "tools": ["supplier.confirm_po", "order.search"], "manifestVersion": "0.8.0"},
    {"id": "eligibility-scheduling", "name": "Eligibility & scheduling", "modelTier": "small", "autonomy": "propose_only",
     "role": "Checks service eligibility against the contract and proposes a slot",
     "tools": ["contract.get", "schedule.slots"], "manifestVersion": "0.8.2"},
]

AGENT_BY_ID = {a["id"]: a for a in AGENTS}
HOSTED_ROLE = {"intake-triage": "intake", "extraction": "extraction", "orchestrator": "orchestrator",
               "business-assistant": "assistant", "communication": "communication"}


def hosted_agent(agent_id: str) -> str | None:
    """Foundry hosted agent serving this agent's model calls, or None when it runs in the API."""
    from ..foundry import Foundry
    role = HOSTED_ROLE.get(agent_id)
    return (Foundry.hosted_agent(role) or None) if role else None


def agent_model(agent_id: str) -> str | None:
    tier = AGENT_BY_ID.get(agent_id, {}).get("modelTier", "rules")
    return MODELS.get(tier)


def agent_tier(agent_id: str) -> str:
    return AGENT_BY_ID.get(agent_id, {}).get("modelTier", "rules")
