"""Business assistant: approval Adaptive Cards (FR-14) and natural-language edits (FR-15)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from ..foundry import foundry, wrap
from ..util import fmt_money, norm

LEVEL_LABEL = {"simple-approval": "Simple approval", "expert-approval": "Expert approval", "escalation": "Escalation",
               "autonomous": "Autonomous"}


def build_card(req, approver_group: str, due_at: str) -> dict:
    p = req.proposal
    facts = [
        {"title": "Request", "value": req.request_id},
        {"title": "Requester", "value": f"{req.requester.name} ({req.requester.party_id})"},
        {"title": "Type", "value": f"{req.request_type} / {req.process_pattern}"},
        {"title": "Value", "value": fmt_money(req.value, "en") if req.value is not None else "-"},
        {"title": "Level", "value": LEVEL_LABEL.get(p.autonomy_level, p.autonomy_level) if p else "-"},
        {"title": "Approver group", "value": approver_group},
        {"title": "Due", "value": due_at},
        {"title": "Policy", "value": f"{req.versions.policy_version} ({req.versions.policy_hash})"},
    ]
    body: list[dict] = [
        {"type": "TextBlock", "text": f"Approval required — {req.subject}", "weight": "Bolder", "size": "Medium", "wrap": True},
        {"type": "FactSet", "facts": facts},
    ]
    if req.findings:
        body.append({"type": "TextBlock", "text": "Findings", "weight": "Bolder", "spacing": "Medium"})
        for f in req.findings[:8]:
            body.append({"type": "TextBlock", "text": f"• [{f.severity}] {f.message}", "wrap": True, "spacing": "None"})
    if p:
        body.append({"type": "TextBlock", "text": "Proposed option", "weight": "Bolder", "spacing": "Medium"})
        body.append({"type": "TextBlock", "text": f"✅ {p.selected.label} — {p.selected.cost_eur:.2f} EUR, "
                                                  f"delivery {p.selected.delivery_date or '-'}", "wrap": True})
        for d in p.selected.details[:5]:
            body.append({"type": "TextBlock", "text": f"  – {d}", "wrap": True, "spacing": "None", "isSubtle": True})
        if p.alternatives:
            body.append({"type": "TextBlock", "text": "Alternatives", "weight": "Bolder", "spacing": "Medium"})
            for a in p.alternatives:
                body.append({"type": "TextBlock", "text": f"◻ {a.label} — {a.cost_eur:.2f} EUR, delivery {a.delivery_date or '-'}",
                             "wrap": True, "spacing": "None"})
        body.append({"type": "TextBlock", "text": "Why", "weight": "Bolder", "spacing": "Medium"})
        body.append({"type": "TextBlock", "text": "; ".join(p.routing_reasons), "wrap": True, "isSubtle": True})
        if p.edit_instruction:
            body.append({"type": "TextBlock", "text": f"Revised (v{p.version}) after: “{p.edit_instruction}”", "wrap": True,
                         "color": "Accent"})
    body.append({"type": "Input.Text", "id": "instruction", "isMultiline": True,
                 "placeholder": "Edit in natural language, e.g. “prefer a single delivery even if it arrives a day later”"})
    body.append({"type": "Input.Text", "id": "reason", "placeholder": "Reason (required)"})
    data = {"requestId": req.request_id, "proposalId": p.proposal_id if p else None}
    return {
        "type": "AdaptiveCard", "$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "version": "1.5",
        "body": body,
        "actions": [
            {"type": "Action.Execute", "title": "Approve", "verb": "approve", "style": "positive", "data": data},
            {"type": "Action.Execute", "title": "Edit", "verb": "edit", "data": data},
            {"type": "Action.Execute", "title": "Reject", "verb": "reject", "style": "destructive", "data": data},
        ],
        "msteams": {"width": "Full"},
    }


EDIT_RULES: list[tuple[list[str], list[str]]] = [
    (["une seule livraison", "un seul envoi", "livraison unique", "en une fois", "en une seule fois", "single delivery",
      "one delivery", "single shipment", "one shipment", "una sola entrega", "un solo envio", "entrega unica"], ["transfer"]),
    (["substitut", "equivalent", "remplac", "ampera", "alternative reference", "sustitu", "equivalente"], ["substitution"]),
    (["split", "deux livraisons", "deux envois", "two deliveries", "two shipments", "partial", "partielle", "dos entregas",
      "au plus vite", "fastest", "as soon as possible"], ["split-delivery"]),
    (["prix demande", "requested price", "precio solicitado", "prix du client", "customer price"], ["opt-requested-prices"]),
    (["retir", "supprim", "remove", "drop", "quitar", "eliminar"], ["opt-drop-discontinued"]),
    (["prix contrat", "contract price", "precio de contrato", "successeur", "successor"], ["opt-standard"]),
    (["remplacement", "replacement", "reenvoi", "reship"], ["opt-replacement"]),
    (["commande complementaire", "complementary", "separate order", "nouvelle commande"], ["opt-complementary"]),
    (["deuxieme creneau", "second slot", "later slot", "plus tard", "segundo hueco"], ["opt-slot-2"]),
    (["sans message", "no message", "silent", "sans prevenir"], ["opt-po-silent"]),
]


def map_instruction_rules(instruction: str, options: list) -> Optional[str]:
    text = norm(instruction)
    for words, targets in EDIT_RULES:
        if any(w in text for w in words):
            for t in targets:
                for o in options:
                    if o.option_id == t or o.kind == t:
                        return o.option_id
    return None


class EditOut(BaseModel):
    optionId: Optional[str] = None
    confidence: float = Field(default=0.7, ge=0, le=1)
    rationale: str = ""


async def map_instruction(req, instruction: str, options: list) -> tuple[Optional[str], str, Optional[object]]:
    """Returns (optionId, method, llm_result)."""
    llm = None
    if foundry.agent_available("assistant"):
        catalog = [{"optionId": o.option_id, "label": o.label, "kind": o.kind, "deliveryDate": o.delivery_date,
                    "costEur": o.cost_eur} for o in options]
        llm = await foundry.agent_json(
            "assistant", "map-edit", {"options": catalog, "instruction": instruction[:500]}, req.correlation_id, EditOut,
            tier="small",
            system="You map an approver's natural-language edit instruction to one of the proposal options. Return JSON "
                   "{\"optionId\": one of the given optionIds or null, \"confidence\": 0..1, \"rationale\": short}.",
            user=f"Options: {catalog}\nInstruction:\n" + wrap(instruction[:500]), max_tokens=120)
        if llm.ok and llm.data.optionId in {o.option_id for o in options}:
            return llm.data.optionId, "LLM (small tier)", llm
    oid = map_instruction_rules(instruction, options)
    return oid, "keyword rules", llm
