"""Business assistant Q&A (FR-18): grounded on a compact snapshot of the requests in the user's scope."""
from __future__ import annotations

import json
import re

from . import capabilities as cap
from .foundry import foundry, wrap
from .kpis import compute as kpis
from .store import store
from .util import fmt_money, norm

BLOCKED = ("AwaitingApproval", "Escalated", "Failed", "AwaitingRequester")


def _why(r) -> str:
    if r.proposal and r.proposal.routing_reasons and r.state in ("AwaitingApproval", "Escalated"):
        return "; ".join(r.proposal.routing_reasons)
    major = [f.message for f in r.findings if f.severity in ("high", "critical")] or [f.message for f in r.findings]
    return "; ".join(major[:3]) or (r.current_step or r.state)


def _snapshot(limit: int = 60) -> list[dict]:
    ordered = store.ordered()
    blocked = [r for r in ordered if r.state in BLOCKED]
    rest = [r for r in ordered if r.state not in BLOCKED][: max(0, limit - len(blocked))]
    out = []
    for r in blocked + rest:
        out.append({"requestId": r.request_id, "subject": r.subject[:80], "requester": r.requester.name, "type": r.request_type,
                    "state": r.state, "value": r.value, "autonomy": r.autonomy_level, "sor": r.sor_reference,
                    "findings": [f"{f.type}:{f.message[:90]}" for f in r.findings[:4]], "approver": r.owner,
                    "slaStatus": r.sla_status})
    return out


async def _deterministic(question: str, lang: str) -> tuple[str, list[dict]]:
    q = norm(question)
    fr = lang == "fr"
    refs: list[dict] = []
    m = re.search(r"req-\d{4}-\d{6}", q)
    if m:
        rid = m.group(0).upper()
        r = store.requests.get(rid)
        if not r:
            return (f"Je ne trouve pas **{rid}** dans votre périmètre." if fr else f"I cannot find **{rid}** in your scope."), []
        refs.append({"requestId": rid, "label": r.subject})
        lines = [f"**{rid}** — {r.subject}", "",
                 f"- {'État' if fr else 'State'}: **{r.state}**" + (f" ({r.autonomy_level})" if r.autonomy_level else ""),
                 f"- {'Demandeur' if fr else 'Requester'}: {r.requester.name} ({r.requester.party_id or 'unverified'})",
                 f"- {'Valeur' if fr else 'Value'}: {fmt_money(r.value, lang)}" if r.value else "",
                 f"- {'Raison' if fr else 'Why'}: {_why(r)}"]
        if r.approval and r.state == "AwaitingApproval":
            lines.append(f"- {'Approbateur' if fr else 'Approver'}: {r.approval.reassigned_to or r.approval.approver_group}, "
                         f"{'échéance' if fr else 'due'} {r.approval.due_at[:16]} ({r.approval.sla_status})")
        return "\n".join(l for l in lines if l), refs
    om = re.search(r"(?:commande|order|pedido)\s*(?:n°|no|#)?\s*(\d{4,6})", q)
    if om:
        oid = om.group(1)
        related = [r for r in store.ordered() if oid in (r.sor_reference or "") or oid in r.subject or
                   (r._ctx.get("status") or {}).get("orderId") == oid]
        try:
            data = await cap.call(None, None, "order.search", {"orderId": oid})
            orders = data.get("orders") or []
        except Exception:  # noqa: BLE001
            orders = []
        if orders:
            o = orders[0]
            ans = (f"**{'Commande' if fr else 'Order'} {oid}** — {o.get('customerName') or o.get('partyId')}: "
                   f"{'statut' if fr else 'status'} **{o.get('status')}**, {fmt_money(o.get('value'), lang)}, "
                   f"{'livraison' if fr else 'delivery'} {o.get('eta') or o.get('deliveryDate')}"
                   + (f", {'expédition' if fr else 'shipment'} {', '.join(o.get('shipmentIds') or [])}" if o.get("shipmentIds") else ""))
        else:
            ans = f"{'Commande' if fr else 'Order'} {oid}: " + ("aucune donnée ERP disponible." if fr else "no ERP data available.")
        for r in related[:3]:
            refs.append({"requestId": r.request_id, "label": r.subject})
            ans += f"\n- {r.request_id}: {r.state} — {r.subject}"
        return ans, refs
    if ("bloq" in q or "blocked" in q or "stuck" in q or "attente" in q) and re.search(r"100\s?(000|k)|100 000|100,000|100\.000", q):
        items = [r for r in store.ordered() if r.state in BLOCKED and (r.value or 0) > 100000]
        if not items:
            return ("Aucune commande de plus de 100 000 € n'est bloquée." if fr else "No order above €100k is blocked."), []
        head = (f"**{len(items)} demande(s) de plus de 100 000 € bloquée(s) :**" if fr else
                f"**{len(items)} request(s) above €100k are blocked:**")
        lines = [head, ""]
        for r in items:
            refs.append({"requestId": r.request_id, "label": r.subject})
            lines.append(f"- **{r.request_id}** — {r.requester.name}, {fmt_money(r.value, lang)}, {r.state}: {_why(r)}")
        return "\n".join(lines), refs
    if "bloq" in q or "blocked" in q or "why" in q or "pourquoi" in q:
        items = [r for r in store.ordered() if r.state in BLOCKED][:10]
        lines = [(f"**{len(items)} demande(s) bloquée(s)**" if fr else f"**{len(items)} blocked request(s)**"), ""]
        for r in items:
            refs.append({"requestId": r.request_id, "label": r.subject})
            lines.append(f"- **{r.request_id}** ({r.state}, {fmt_money(r.value, lang)}): {_why(r)}")
        return "\n".join(lines), refs
    if "approv" in q or "approbation" in q or "valider" in q or "validation" in q:
        items = [r for r in store.ordered() if r.state == "AwaitingApproval"]
        lines = [(f"**{len(items)} demande(s) en attente d'approbation**" if fr else f"**{len(items)} request(s) awaiting approval**"), ""]
        for r in items:
            refs.append({"requestId": r.request_id, "label": r.subject})
            lines.append(f"- **{r.request_id}** — {r.requester.name}, {r.autonomy_level}, SLA {r.sla_status}: {_why(r)[:140]}")
        return "\n".join(lines), refs
    k = kpis()
    ans = ((f"Aujourd'hui : **{k['requestsToday']}** demandes, taux sans intervention **{k['touchlessRate']:.0%}**, "
            f"**{k['awaitingApproval']}** en attente d'approbation, **{k['blockedRequests']}** bloquées "
            f"({fmt_money(k['blockedValue'], lang)}), temps médian **{k['medianProcessingSeconds']:.0f} s**.")
           if fr else
           (f"Today: **{k['requestsToday']}** requests, touchless rate **{k['touchlessRate']:.0%}**, "
            f"**{k['awaitingApproval']}** awaiting approval, **{k['blockedRequests']}** blocked "
            f"({fmt_money(k['blockedValue'], lang)}), median processing **{k['medianProcessingSeconds']:.0f} s**."))
    return ans, refs


async def ask(question: str, language: str = "fr", correlation_id: str = "") -> dict:
    lang = language if language in ("fr", "en") else "fr"
    det, refs = await _deterministic(question, lang)
    if foundry.agent_available("assistant"):
        snapshot = {"computedAnswer": det, "kpis": {k: v for k, v in kpis().items() if k != "throughput"},
                    "requests": _snapshot()}
        res = await foundry.agent_text(
            "assistant", "ask", {"snapshot": json.loads(json.dumps(snapshot, default=str)), "question": question[:500],
                                 "language": lang}, correlation_id, tier="standard",
            system=f"You are the business assistant of an order management control tower. Answer the employee's "
                        f"question in {'French' if lang == 'fr' else 'English'}, in concise markdown, using ONLY the JSON "
                        "snapshot provided. 'computedAnswer' was computed by the control tower from the complete data: "
                        "treat its facts (counts, request ids, values, reasons) as authoritative, keep all of them, and "
                        "only improve the wording or add context from 'requests'. Cite request ids in bold "
                        "(e.g. **REQ-2026-000123**). If neither contains the answer, say so.",
            user="Snapshot:\n" + wrap(json.dumps(snapshot, ensure_ascii=False, default=str)[:24000])
            + "\n\nQuestion:\n" + wrap(question[:500]), max_tokens=600)
        if res.ok and res.text.strip():
            ids = sorted(set(re.findall(r"REQ-\d{4}-\d{6}", res.text)))
            refs2 = [{"requestId": i, "label": store.requests[i].subject} for i in ids if i in store.requests]
            return {"answer": res.text.strip(), "references": refs2 or refs, "grounded": True, "model": res.model}
    return {"answer": det, "references": refs, "grounded": True, "model": None}
