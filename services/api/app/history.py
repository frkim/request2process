"""History seeding: ~90 synthetic requests over the last 7 days (no estate calls)."""
from __future__ import annotations

import random
from datetime import datetime, timedelta
from typing import Optional

from . import config, policy
from .agents.registry import AGENT_BY_ID
from .audit import audit
from .models import (ApprovalInfo, Decision, Finding, Message, Outcome, Proposal, ProposalOption, Request, Requester,
                     RequestLine, SorReference, Step, ThreadMessage, ToolCall, Transition, Versions, Attachment)
from .store import store
from .util import add_business_days, iso, short_id, utcnow

CUSTOMERS = [
    ("C-10021", "Électricité Martin SARL", "commandes@elec-martin.example", "fr", "FR01", "Sophie Martin"),
    ("C-10045", "Bati-Pro Distribution", "achats@batipro.example", "fr", "FR01", "Julien Ferrand"),
    ("C-10078", "Installelec Rhône", "appro@installelec-rhone.example", "fr", "FR01", "Nicolas Garnier"),
    ("C-10112", "Habitat Énergie Services", "commandes@habitat-energie.example", "fr", "FR01", "Amélie Roux"),
    ("C-10150", "Groupe Hospitalier Saint-Luc", "services.techniques@gh-saintluc.example", "fr", "FR01", "Philippe Lambert"),
    ("C-20003", "Instalaciones Levante S.L.", "pedidos@inst-levante.example", "es", "ES01", "Javier Martínez"),
    ("C-30007", "Northbridge Facilities Ltd", "orders@northbridge-fm.example", "en", "FR01", "Oliver Hughes"),
    ("C-10204", "Lumière & Habitat", "contact@lumiere-habitat.example", "fr", "FR01", "Sophie Garnier"),
    ("C-10233", "Elec Services Lyonnais", "achats@elec-services-lyonnais.example", "fr", "FR01", "Marc Perrin"),
    ("C-10251", "Domotique Alpes", "commandes@domotique-alpes.example", "fr", "FR01", "Hugo Bernard"),
    ("C-10267", "Volt Rénovation", "appro@volt-renovation.example", "fr", "FR01", "Isabelle Faure"),
    ("C-10289", "Provence Électricité Générale", "adv@provence-elec.example", "fr", "FR01", "Laurent Mathieu"),
    ("C-10302", "Atelier Leclerc Électricité", "contact@leclerc-elec.example", "fr", "FR01", "Pierre Leclerc"),
    ("C-10315", "Normandie Câblage", "achats@normandie-cablage.example", "fr", "FR01", "Céline Petit"),
    ("C-20001", "Electro Mediterráneo S.A.", "compras@electro-mediterraneo.example", "es", "ES01", "Jorge Navarro"),
    ("C-30002", "Brightwell Maintenance", "purchasing@brightwell.example", "en", "FR01", "Emma Walsh"),
]
PRODUCTS = [
    ("VLT-ID40-30", "Interrupteur différentiel 2P 40A 30mA type AC", "PCE", 46.50),
    ("KBL-ICTA-20-100", "Gaine ICTA 20 mm couronne 100 m", "ROL", 38.90),
    ("LMX-PL600-36W-G2", "Dalle LED 600×600 36W 4000K UGR<19 G2", "PCE", 52.00),
    ("KBL-RO2V-3G2.5-100", "Câble R2V 3G2,5 mm² couronne 100 m", "ROL", 128.00),
    ("AMP-DJ16-1P", "Disjoncteur 1P+N 16A courbe C 6kA (Ampera)", "PCE", 10.15),
    ("VLT-CT25-2NO", "Contacteur modulaire 25A 2NO 230V", "PCE", 31.40),
    ("VLT-TL16-1NO", "Télérupteur modulaire 16A 1NO 230V", "PCE", 27.60),
    ("LMX-HB12W-DET", "Hublot LED 12W IP65 avec détecteur", "PCE", 28.50),
    ("LMX-BAES-45LM", "Bloc autonome d'évacuation BAES 45 lm LED", "PCE", 38.00),
    ("VLT-PF-T2-40KA", "Parafoudre modulaire type 2 1P+N 40kA", "PCE", 96.50),
    ("KBL-H07RNF-3G2.5-50", "Câble souple H07RN-F 3G2,5 mm² couronne 50 m", "ROL", 148.00),
    ("VLT-ID40-4P-30", "Interrupteur différentiel 4P 40A 30mA type AC", "PCE", 132.00),
    ("VLT-PEI-1PN-13", "Peigne d'alimentation 1P+N 13 modules", "PCE", 8.90),
    ("KBL-BOX-DER-100", "Boîte de dérivation étanche 100×100 mm IP55", "PCE", 3.40),
    ("VLT-IS40-2P", "Interrupteur-sectionneur modulaire 2P 40A", "PCE", 18.90),
    ("LMX-PR30W-DET", "Projecteur LED 30W 4000K IP65 avec détecteur", "PCE", 39.00),
]
APPROVERS = ["m.dupont@contoso-demo.example", "s.leroy@contoso-demo.example", "credit.manager@contoso-demo.example"]
SITES = ["Villeurbanne", "Vénissieux", "Grenoble", "Lyon 7e", "Saint-Étienne", "Marseille", "Valence", "Annecy"]
MODEL_FOR = {"small": config.MODEL_SMALL, "multimodal": config.MODEL_STANDARD, "standard": config.MODEL_STANDARD,
             "reasoning": config.MODEL_REASONING}
STEP_TOOLS = {
    "context": [("party.resolve", "rest", "crm"), ("contract.get", "rest", "erp"), ("history.get", "rest", "crm")],
    "validation": [("price.get", "rest", "erp"), ("credit.get", "rest", "erp")],
    "availability": [("inventory.check", "rest", "wms")],
    "status-lookup": [("order.search", "rest", "erp"), ("carrier.track", "a2a", "carrier")],
    "change-check": [("order.search", "rest", "erp")],
    "evidence": [("invoice.get", "rest", "erp"), ("carrier.pod", "a2a", "carrier"), ("price.get", "rest", "erp")],
    "po-confirmation": [("supplier.confirm_po", "a2a", "supplier"), ("order.search", "rest", "erp")],
    "eligibility": [("schedule.slots", "rest", "itsm")],
}
EXEC_TOOL = {"sales-order": ("order.create", "erp"), "order-change": ("order.update", "erp"), "claim": ("credit_note.propose", "erp"),
             "supplier-confirmation": ("purchase_order.update", "erp"), "service-request": ("slot.book", "itsm")}


def _subject_body(rng: random.Random, rtype: str, lang: str, cust: tuple, oid: int, ref: str) -> tuple[str, str]:
    contact = cust[5]
    site = rng.choice(SITES)
    if rtype == "sales-order":
        s = {"fr": rng.choice([f"Commande {ref}", f"Bon de commande {ref} — chantier {site}", f"Réassort agence {site}",
                               f"Commande matériel {site} — réf. {ref}"]),
             "en": rng.choice([f"Purchase order {ref}", f"Order for the {site} project"]),
             "es": rng.choice([f"Pedido {ref}", f"Pedido obra {site}"])}[lang]
        b = {"fr": f"Bonjour,\n\nMerci d'enregistrer la commande ci-dessous (notre référence : {ref}).\n\nCordialement,\n{contact}",
             "en": f"Hello,\n\nPlease process the order below (our reference: {ref}).\n\nKind regards,\n{contact}",
             "es": f"Buenos días:\n\nLes rogamos tramiten el pedido adjunto (nuestra referencia: {ref}).\n\nUn saludo,\n{contact}"}[lang]
    elif rtype == "order-status-query":
        s = {"fr": rng.choice([f"Où en est ma commande {oid} ?", f"Suivi commande {oid}", f"Date de livraison commande {oid}"]),
             "en": f"Where is my order {oid}?", "es": f"¿Dónde está mi pedido {oid}?"}[lang]
        b = {"fr": f"Bonjour,\n\nPouvez-vous me donner la date de livraison de la commande {oid} ?\n\nMerci,\n{contact}",
             "en": f"Hi,\n\nCould you tell me when order {oid} will be delivered?\n\nThanks,\n{contact}",
             "es": f"Hola:\n\n¿Podrían indicarme la fecha de entrega del pedido {oid}?\n\nGracias,\n{contact}"}[lang]
    elif rtype == "order-change":
        s, b = f"Modification commande {oid}", f"Bonjour,\n\nMerci de décaler la livraison de la commande {oid} de deux jours.\n\n{contact}"
    elif rtype == "claim":
        s, b = (f"Réclamation commande {oid} — produits endommagés",
                f"Bonjour,\n\nPlusieurs articles de la commande {oid} sont arrivés endommagés, réserves sur le bon de livraison.\n\n{contact}")
    elif rtype == "supplier-confirmation":
        s, b = (f"Accusé de réception PO-{77700 + oid % 90}", "Bonjour,\n\nNous confirmons votre commande aux conditions convenues.\n\nService ADV")
    elif rtype == "service-request":
        s, b = ("Demande d'intervention — thermographie tableaux", f"Bonjour,\n\nMerci de planifier une thermographie des tableaux divisionnaires.\n\n{contact}")
    else:
        s = rng.choice(["Newsletter : les nouveautés Lumexa de l'hiver", "Invitation webinaire efficacité énergétique",
                        "Offre exceptionnelle référencement SEO", "Partenariat commercial — salon Batimat"])
        b = "Bonjour,\n\nDécouvrez nos offres exclusives. Pour vous désabonner, cliquez ici.\n"
    return s, b


def _build(rng: random.Random, *, seq: int, rtype: str, cust: tuple, received: datetime, end: str, level: str,
           channel: str = "email", lines_spec: Optional[list] = None, findings_spec: Optional[list] = None,
           human: Optional[str] = None, human_wait_min: float = 0, sor_id: Optional[str] = None, subject: Optional[str] = None,
           body: Optional[str] = None, sender: Optional[str] = None, display: Optional[str] = None,
           attachments: Optional[list] = None, profile_id: str = "key-account-hotl", verified: bool = True,
           approval_group: Optional[str] = None, value: Optional[float] = None) -> Request:
    from .agents.intake import TYPE_PATTERN
    from .workflow import STEP_DEFS, plan_for
    pid, name, address, lang, entity, contact = cust
    rid = f"REQ-{received.year}-{seq:06d}"
    oid = rng.randint(4300, 4599)
    ref = f"{name.split()[0][:3].upper()}-{received.year}-{rng.randint(1000, 9999)}"
    s, b = _subject_body(rng, rtype, lang, cust, oid, ref)
    subject = subject or s
    body = body or b
    pattern, workstream = TYPE_PATTERN[rtype]
    sender = (sender or address).lower()
    msg = Message(from_=sender, display_name=display or name, to=config.SHARED_MAILBOX, subject=subject, body=body,
                  received_at=iso(received), thread_id=f"thr-h-{short_id()}", attachments=attachments or [])
    req = Request(request_id=rid, subject=subject, requester=Requester(name=name, address=sender, display_name=display or name,
                                                                       type=("supplier" if rtype == "supplier-confirmation" else "business-customer") if verified else "unknown",
                                                                       party_id=pid if verified else None, verified=verified),
                  channel=channel, request_type=rtype, process_pattern=pattern, workstream=workstream, entity=entity,
                  language=lang, received_at=iso(received), profile_id=profile_id, message=msg,
                  correlation_id=f"corr-{short_id()}", versions=Versions(**policy.versions(profile_id)))
    req._history = True
    req.thread.append(ThreadMessage(message_id=f"MSG-{short_id()}", direction="inbound", from_=sender, to=config.SHARED_MAILBOX,
                                    subject=subject, body=body, at=iso(received), language=lang, kind="request", request_id=rid))
    # lines
    if rtype == "sales-order":
        spec = lines_spec or [(p, rng.choice([6, 10, 12, 20, 24, 36, 48])) for p in rng.sample(PRODUCTS, rng.randint(1, 7))]
        for i, (p, q) in enumerate(spec):
            sku, desc, unit, lp = p
            q = q if unit != "ROL" else max(1, q // 4)
            cp = round(lp * 0.87, 2)
            req.lines.append(RequestLine(line_no=i + 1, requested_ref=sku, requested_description=desc, resolved_sku=sku,
                                         resolved_description=desc, quantity=q, unit=unit, contract_price=cp,
                                         requested_date=add_business_days(received.date(), 3).isoformat(),
                                         promised_date=add_business_days(received.date(), rng.choice([1, 2, 3])).isoformat(),
                                         site=rng.choice(["LYS", "LYS", "PNO", "MRS"]), availability="available",
                                         confidence=round(rng.uniform(0.93, 0.995), 2),
                                         status="confirmed" if end == "Closed" else "needs-approval" if end == "AwaitingApproval" else "ok",
                                         changed_by_step="execution" if end == "Closed" else "validation"))
        req.value = value or round(sum(l.quantity * (l.contract_price or 0) for l in req.lines), 2)
    elif rtype in ("claim",):
        req.value = value or round(rng.uniform(80, 900), 2)
    elif rtype == "order-change":
        req.value = value
    for fs in findings_spec or []:
        req.findings.append(Finding(finding_id=f"F-{len(req.findings) + 1:02d}-{short_id()[:4]}", **fs))
    # steps & transitions
    t = received + timedelta(seconds=rng.uniform(2, 20))
    names = ["screening", "classification"] + plan_for(rtype)
    if end == "Rejected":
        names = ["screening", "classification"]
    if end == "Escalated":
        names = ["screening", "classification", "case-file"]
    trans = [Transition(at=iso(received), from_=None, to="Received", actor_id="channel-gateway", reason=f"Received via {channel}")]
    state = "Received"

    def go(to: str, actor: str, reason: str, at: datetime) -> None:
        nonlocal state
        trans.append(Transition(at=iso(at), from_=state, to=to, actor_id=actor, reason=reason))
        state = to

    after = {"classification": ("Qualified", "intake-triage"), "extraction": ("Extracted", "extraction"),
             "context": ("Enriched", "context"), "proposal": ("ProposalReady", "orchestrator"),
             "execution": ("Executed", "execution"), "reply": ("Replied", "communication")}
    checks_last = {"sales-order": "availability", "order-change": "change-check", "order-status-query": "status-lookup",
                   "claim": "evidence", "supplier-confirmation": "po-confirmation", "service-request": "eligibility"}
    total_cost = 0.0
    stop = False
    for n, sname in enumerate(names):
        label, agent, base = STEP_DEFS[sname]
        tier = AGENT_BY_ID[agent]["modelTier"]
        st = Step(step_id=f"{rid}-S{n + 1:02d}", name=sname, label=label, agent_id=agent, model_tier=tier)
        req.steps.append(st)
        if stop:
            st.status = "skipped" if end in ("Closed", "Rejected", "Escalated") else "pending"
            continue
        if sname == "sourcing" or (sname == "approval" and level == "autonomous") or \
                (sname == "execution" and pattern == "inform"):
            st.status = "skipped"
            st.outcome = "Not required"
            continue
        dur = base * rng.uniform(0.7, 1.7) + (rng.uniform(0.05, 0.6) if tier != "rules" else 0)
        if sname == "approval":
            dur = human_wait_min * 60
        st.started_at = iso(t)
        t = t + timedelta(seconds=dur)
        st.ended_at = iso(t)
        st.duration_ms = int(dur * 1000)
        st.status = "succeeded"
        st.attempts = 1
        st.confidence = round(rng.uniform(0.9, 0.99), 2)
        if tier in MODEL_FOR and sname not in ("approval",):
            st.model = MODEL_FOR[tier] if sname != "screening" else "prompt-shields"
            st.cost_eur = round(rng.uniform(0.00005, 0.0006) if tier != "reasoning" else rng.uniform(0.001, 0.003), 6)
        else:
            st.model_tier = "rules"
        total_cost += st.cost_eur
        for capn, route, target in STEP_TOOLS.get(sname, []):
            st.tool_calls.append(ToolCall(capability=capn, route=route, target=target, at=st.started_at,
                                          duration_ms=rng.randint(8, 140), ok=True, summary="ok"))
        if sname == "extraction" and req.lines:
            st.tool_calls.append(ToolCall(capability="product.search", route="rest", target="erp", at=st.started_at,
                                          duration_ms=rng.randint(10, 60), ok=True, summary=f"{len(req.lines)} line(s) resolved"))
            st.outcome = f"{len(req.lines)} line(s) extracted — deterministic parser + catalogue reconciliation"
        elif sname == "screening":
            st.outcome = "No injection, exfiltration or malicious attachment detected (Prompt Shields + heuristics)"
            if end == "Escalated":
                st.outcome = "2 threat indicator(s): malicious-attachment, suspicious-link"
        elif sname == "classification":
            st.outcome = f"{rtype} ({pattern}), language {lang}"
        elif sname == "policy":
            st.outcome = f"{level}"
        elif sname == "execution":
            capn, target = EXEC_TOOL.get(rtype, ("order.create", "erp"))
            ok = end != "Failed"
            st.tool_calls.append(ToolCall(capability=capn, route="rest", target=target, at=st.started_at,
                                          duration_ms=rng.randint(30, 200), ok=ok, summary=f"{sor_id or 'ok'}" if ok else "unavailable: HTTP 503"))
            if not ok:
                for a in (2, 3):
                    st.tool_calls.append(ToolCall(capability=capn, route="rest", target=target, at=st.started_at,
                                                  duration_ms=5000, ok=False, summary=f"unavailable: timeout (attempt {a}/3)"))
                st.status = "failed"
                st.attempts = 3
                st.error = "ERP unavailable after 3 attempts"
                st.outcome = "Failed: ERP unavailable after 3 attempts"
            else:
                st.outcome = f"{sor_id} created" if sor_id else "Written"
        elif sname == "reply":
            st.outcome = f"Reply sent to {sender} in {lang}"
        elif sname == "case-file":
            st.outcome = "Escalation case file prepared for the security contact"
        else:
            st.outcome = st.outcome or "Completed"
        store.metrics[agent].record(st.duration_ms, st.status != "failed", st.cost_eur, at=st.ended_at,
                                    escalated=(sname == "case-file"))
        # transitions
        if sname == "classification":
            if end == "Rejected":
                go("Rejected", "intake-triage", "Out of scope: newsletter / advertising", t)
                go("Closed", "intake-triage", "Rejected requests are closed without reply (FR-03)", t)
                stop = True
                continue
            if end == "Escalated":
                continue
            go("Qualified", "intake-triage", f"Classified as {rtype}", t)
        elif sname == "case-file":
            go("Escalated", "intake-triage", "FR-36: malicious attachment and suspicious link; escalated, no write", t)
            stop = True
        elif sname in after:
            go(after[sname][0], after[sname][1], "ok", t)
            if sname == "reply":
                go("Closed", "workflow", "Completed", t)
        if sname == checks_last.get(rtype):
            go("Checked", "orchestrator", "Checks completed", t)
            if pattern == "inform":
                go("ProposalReady", "order-status", "Grounded answer ready", t)
        if sname == "policy":
            if level == "autonomous":
                req.decisions.append(Decision(decision_id=f"D-{short_id()[:8]}", at=iso(t), actor_type="agent",
                                              actor_id="policy-engine", action="auto-approve", reason="Within autonomous limits"))
                if pattern != "inform":
                    go("Executing", "policy-engine", "Within autonomy level", t)
            else:
                go("AwaitingApproval", "policy-engine", f"{level}", t)
                if end == "AwaitingApproval":
                    st_next = Step(step_id=f"{rid}-S{n + 2:02d}", name="approval", label=STEP_DEFS["approval"][0],
                                   agent_id="business-assistant", status="waiting", started_at=iso(t), model_tier="standard",
                                   outcome=f"Waiting for {level} by {approval_group}")
                    st_next.tool_calls.append(ToolCall(capability="teams.adaptiveCard", route="rest", target="microsoft-teams",
                                                       at=iso(t), ok=True, summary=f"Adaptive Card posted to {approval_group}"))
                    req.steps.append(st_next)
                    stop = True
                    names_rest = [x for x in names[n + 1:] if x != "approval"]
                    for m, x in enumerate(names_rest):
                        lbl, ag, _ = STEP_DEFS[x]
                        req.steps.append(Step(step_id=f"{rid}-S{n + 3 + m:02d}", name=x, label=lbl, agent_id=ag,
                                              model_tier=AGENT_BY_ID[ag]["modelTier"]))
                    break
        if sname == "approval" and level != "autonomous":
            req.decisions.append(Decision(decision_id=f"D-{short_id()[:8]}", at=iso(t), actor_type="human", actor_id=human or APPROVERS[0],
                                          action="approve", reason=rng.choice(["Prix validé avec le commercial", "OK client",
                                                                               "Validé, client informé", "Approved after credit review"])))
            req.human_wait_seconds = round(human_wait_min * 60, 1)
            go("Executing", human or APPROVERS[0], "Approved", t)
        if sname == "execution" and end == "Failed":
            trans.append(Transition(at=iso(t), from_="Executing", to="Failed", actor_id="execution",
                                    reason="Technical error after retries: ERP unavailable"))
            state = "Failed"
            req.findings.append(Finding(finding_id=f"F-{len(req.findings) + 1:02d}-{short_id()[:4]}", type="technical",
                                        severity="high", raised_by="execution",
                                        message="Technical failure in execution: ERP unavailable after 3 attempts",
                                        data={"capability": "order.create", "attempts": 3}))
            stop = True
        t = t + timedelta(seconds=rng.uniform(0.05, 0.4))
    req.transitions = trans
    req.state = state  # type: ignore[assignment]
    req.updated_at = trans[-1].at
    req.autonomy_level = level if end != "Rejected" else "autonomous"  # type: ignore[assignment]
    # proposal
    if end not in ("Rejected", "Escalated") and rtype != "off-topic":
        kind = {"order-status-query": "reply-only", "claim": "credit-note", "supplier-confirmation": "po-update",
                "service-request": "slot-booking", "order-change": "change"}.get(rtype, "standard")
        opt = ProposalOption(option_id="opt-standard" if kind == "standard" else f"opt-{kind}", label={
            "standard": "Create order as requested at contract conditions", "reply-only": "Grounded status answer (no write)",
            "credit-note": f"Credit note {req.value or 0:.2f} EUR", "po-update": "Update purchase order and inform customers",
            "slot-booking": "Book first available slot", "change": "Update the order"}[kind], kind=kind, selected=True, score=0.93,
            delivery_date=add_business_days(received.date(), 2).isoformat(), impact="No impact on other orders",
            details=[f"{len(req.lines)} line(s)"] if req.lines else [])
        opt._plan = {"deliveryMode": "single", "transfers": [], "priceSource": "contract"} if kind == "standard" else {"replyOnly": kind == "reply-only"}
        reasons = ["Within autonomous limits (value ≤ 20,000 EUR, prices compliant, stock available, verified requester)"] \
            if level == "autonomous" else [f.get("message") for f in (findings_spec or []) if f.get("message")] or [level]
        req.proposal = Proposal(proposal_id=f"P-{rid[-6:]}-1-{short_id()[:4]}", summary=f"{name}: {opt.label}", selected=opt,
                                confidence=0.93, justification="Selected option consistent with the findings and the policy.",
                                cited_findings=[f.finding_id for f in req.findings], data_used=["party.resolve", "contract.get", "price.get"],
                                total_value=req.value, autonomy_level=level, routing_reasons=reasons, created_at=iso(received))
        req.proposal_history = [req.proposal]
    if end == "Closed":
        req.closed_at = trans[-1].at
        total = (t - received).total_seconds()
        req.processing_seconds = round(total - req.human_wait_seconds, 1)
        req.touchless = level == "autonomous" or rtype == "off-topic"
        req.outcome = Outcome(processing_seconds=req.processing_seconds, human_wait_seconds=req.human_wait_seconds,
                              touchless=bool(req.touchless), reply_message_id=f"MSG-{short_id()}" if rtype != "off-topic" else None)
        if sor_id and rtype in EXEC_TOOL:
            sys, typ = {"sales-order": ("erp", "sales-order"), "order-change": ("erp", "sales-order"),
                        "claim": ("erp", "credit-note"), "supplier-confirmation": ("erp", "purchase-order"),
                        "service-request": ("itsm", "booking")}[rtype]
            req.outcome.sor_references.append(SorReference(system=sys, type=typ, id=sor_id))
            req.sor_reference = {"sales-order": f"ERP order {sor_id}", "order-change": f"ERP order {sor_id}",
                                 "claim": f"ERP credit note {sor_id}", "supplier-confirmation": f"ERP {sor_id}",
                                 "service-request": f"ITSM booking {sor_id}"}[rtype]
        if rtype != "off-topic":
            reply_at = trans[-1].at
            req.thread.append(ThreadMessage(message_id=req.outcome.reply_message_id or f"MSG-{short_id()}", direction="outbound",
                                            from_=config.SHARED_MAILBOX, to=sender, subject="RE: " + subject,
                                            body={"fr": "Bonjour,\n\nVotre demande a bien été traitée.\n\nCordialement,\nService ADV — Contoso Distribution",
                                                  "en": "Hello,\n\nYour request has been processed.\n\nKind regards,\nContoso Distribution",
                                                  "es": "Buenos días:\n\nSu solicitud ha sido tramitada.\n\nAtentamente,\nContoso Distribution"}[lang],
                                            at=reply_at, language=lang, kind="reply", request_id=rid))
    if end == "Rejected":
        req.closed_at = trans[-1].at
        req.processing_seconds = round((t - received).total_seconds(), 1)
        req.touchless = True
        req.decisions.append(Decision(decision_id=f"D-{short_id()[:8]}", at=req.closed_at, actor_type="agent",
                                      actor_id="intake-triage", action="reject", reason="Out of scope"))
    if end == "Escalated":
        req.owner = policy.BACKUP_GROUP
        req.decisions.append(Decision(decision_id=f"D-{short_id()[:8]}", at=trans[-1].at, actor_type="agent",
                                      actor_id="orchestrator", action="escalate", reason="FR-36: unsafe content"))
        req._wait_started = trans[-1].at
    if end == "AwaitingApproval":
        due = received + timedelta(seconds=rng.uniform(20, 60)) + timedelta(seconds=policy.APPROVAL_SLA_SECONDS)
        requested = due - timedelta(seconds=policy.APPROVAL_SLA_SECONDS)
        req.approval = ApprovalInfo(approver_group=approval_group or policy.SIMPLE_GROUP, level=level,
                                    requested_at=iso(requested), due_at=iso(due))
        from .agents.approval import build_card
        req.approval.card = build_card(req, req.approval.approver_group, req.approval.due_at)
        req.owner = req.approval.approver_group
        req._wait_started = iso(requested)
    if end == "Failed":
        req.owner = "operators-fr01@contoso-demo.example"
        req._flags["failedStep"] = "execution"
        req._wait_started = trans[-1].at
    req.sla_due_at = iso(received + timedelta(hours=4))
    req.progress = 1.0 if end in ("Closed", "Rejected") else round(sum(1 for s in req.steps if s.status in ("succeeded", "skipped")) / max(1, len(req.steps)), 3)
    req.current_step = None if end in ("Closed", "Rejected") else (req.step("approval").label if end == "AwaitingApproval" and req.step("approval")
                                                                     else "Escalation case file" if end == "Escalated" else "Execution in systems of record")
    return req


def _working_time(rng: random.Random, now: datetime, days_back: float) -> datetime:
    t = now - timedelta(days=days_back)
    while t.weekday() >= 5:
        t -= timedelta(days=1)
    t = t.replace(hour=rng.choice([7, 8, 8, 9, 9, 10, 10, 11, 13, 14, 14, 15, 16, 17]), minute=rng.randint(0, 59),
                  second=rng.randint(0, 59))
    if t > now - timedelta(minutes=30):
        t = now - timedelta(minutes=rng.randint(30, 240))
    return t


def seed() -> None:
    rng = random.Random(config.SEED)
    now = utcnow()
    specs = []
    types = (["sales-order"] * 48 + ["order-status-query"] * 20 + ["order-change"] * 6 + ["claim"] * 5 +
             ["supplier-confirmation"] * 3 + ["service-request"] * 3 + ["off-topic"] * 4)
    for i, rtype in enumerate(types):
        received = _working_time(rng, now, rng.uniform(0.05, 7.0))
        cust = rng.choice(CUSTOMERS[:7] * 2 + CUSTOMERS[7:]) if rtype != "supplier-confirmation" else \
            ("S-500", "Voltis Industrie", "adv@voltis-industrie.example", "fr", "FR01", "Service ADV")
        if rtype == "off-topic":
            cust = ("", "Marketing Lumexa", rng.choice(["news@lumexa-marketing.example", "events@salon-elec.example",
                                                         "contact@seo-booster.example"]), "fr", "FR01", "")
        if rtype in ("sales-order",):
            level = "autonomous" if rng.random() < 0.66 else rng.choice(["simple-approval", "simple-approval", "expert-approval"])
        elif rtype == "order-status-query":
            level = "autonomous"
        elif rtype in ("claim", "order-change", "supplier-confirmation"):
            level = "simple-approval" if rng.random() < 0.8 else "autonomous"
        else:
            level = "autonomous"
        specs.append((received, rtype, cust, level))
    specs.sort(key=lambda s: s[0])
    seq = 0
    order_no = 3900
    for received, rtype, cust, level in specs:
        seq += 1
        end = "Rejected" if rtype == "off-topic" else "Closed"
        channel = "a2a" if rtype == "supplier-confirmation" and rng.random() < 0.5 else \
            rng.choice(["email"] * 7 + ["teams", "portal", "api"])
        findings = []
        human = None
        wait = 0.0
        if level != "autonomous":
            human = rng.choice(APPROVERS)
            wait = rng.uniform(6, 95)
            if rtype == "sales-order":
                pct = round(rng.uniform(0.6, 2.9), 1)
                findings.append({"type": "price_variance", "severity": "medium", "raised_by": "validation", "line_no": 1,
                                 "message": f"Line 1: requested price {pct:+.1f}% above contract", "data": {"variancePct": pct,
                                                                                                            "varianceAmount": round(rng.uniform(5, 120), 2)}})
        order_no += 1
        sor = {"sales-order": str(order_no), "order-change": str(rng.randint(4300, 4599)), "claim": f"CN-2026-{300 + seq:05d}",
               "supplier-confirmation": f"PO-{77700 + seq}", "service-request": f"SB-{8800 + seq}"}.get(rtype)
        req = _build(rng, seq=seq, rtype=rtype, cust=cust, received=received, end=end, level=level, channel=channel,
                     findings_spec=findings, human=human, human_wait_min=wait, sor_id=sor,
                     verified=rtype != "off-topic")
        store.requests[req.request_id] = req
    # ----- current situations
    p = {x[0]: x for x in PRODUCTS}
    seq += 1
    r = _build(rng, seq=seq, rtype="sales-order", cust=CUSTOMERS[1], received=now - timedelta(minutes=50), end="AwaitingApproval",
               level="simple-approval", approval_group=policy.SIMPLE_GROUP,
               lines_spec=[(p["KBL-RO2V-3G2.5-100"], 48), (p["VLT-ID40-30"], 24), (p["LMX-HB12W-DET"], 36)],
               findings_spec=[{"type": "price_variance", "severity": "medium", "raised_by": "validation", "line_no": 2,
                               "message": "Line 2 VLT-ID40-30: requested 40.70 vs contract 39.90 EUR (+2.0%, +19.20 EUR on 24 PCE)",
                               "data": {"sku": "VLT-ID40-30", "requestedPrice": 40.70, "contractPrice": 39.90, "variancePct": 2.0,
                                        "varianceAmount": 19.2, "quantity": 24}}])
    store.requests[r.request_id] = r
    seq += 1
    r = _build(rng, seq=seq, rtype="sales-order", cust=CUSTOMERS[0], received=now - timedelta(hours=3, minutes=6),
               end="AwaitingApproval", level="expert-approval", approval_group=policy.EXPERT_GROUP,
               subject="Commande programme Confluence — lot électricité (réf. EM-2026-1150)",
               lines_spec=[(p["KBL-RO2V-3G2.5-100"], 1200), (p["VLT-ID40-4P-30"], 220), (p["LMX-PL600-36W-G2"], 400),
                           (p["VLT-PF-T2-40KA"], 160), (p["VLT-ID40-30"], 480)], value=128400.0,
               findings_spec=[])
    r.proposal.routing_reasons = ["BR-05: order value 128,400 EUR above simple approval limit 100,000 EUR"]
    r.findings = []
    store.requests[r.request_id] = r
    seq += 1
    r = _build(rng, seq=seq, rtype="sales-order", cust=CUSTOMERS[3], received=now - timedelta(hours=4, minutes=22),
               end="AwaitingApproval", level="expert-approval", approval_group=policy.EXPERT_GROUP,
               subject="Commande résidence Les Terrasses — HES-2026-0741",
               lines_spec=[(p["KBL-RO2V-3G2.5-100"], 1600), (p["VLT-ID40-4P-30"], 300), (p["LMX-PL600-36W-G2"], 320)],
               value=104900.0,
               findings_spec=[{"type": "credit_limit", "severity": "high", "raised_by": "validation",
                               "message": "Order value €104,900.00 exceeds available credit €12,000.00 (limit €60,000.00, exposure €48,000.00)",
                               "data": {"creditLimit": 60000, "exposure": 48000, "available": 12000, "orderValue": 104900,
                                        "excess": 92900}}])
    r.proposal.routing_reasons = ["BR-06: Order value €104,900.00 exceeds available credit €12,000.00; credit manager decision required, agents never release a block",
                                  "BR-05: order value 104,900 EUR above simple approval limit 100,000 EUR"]
    store.requests[r.request_id] = r
    seq += 1
    r = _build(rng, seq=seq, rtype="sales-order", cust=CUSTOMERS[6], received=now - timedelta(minutes=21), end="AwaitingApproval",
               level="simple-approval", approval_group=policy.SIMPLE_GROUP,
               lines_spec=[(p["LMX-BAES-45LM"], 40), (p["VLT-TL16-1NO"], 24)],
               findings_spec=[{"type": "discontinued_item", "severity": "medium", "raised_by": "validation", "line_no": 1,
                               "message": "Line 1: requested emergency light reference discontinued, successor LMX-BAES-45LM proposed",
                               "data": {"sku": "LMX-BAES-45LM-V1", "successorSku": "LMX-BAES-45LM"}}])
    store.requests[r.request_id] = r
    seq += 1
    r = _build(rng, seq=seq, rtype="sales-order", cust=("", "Service Facturation", "facturation@secure-pay.example", "fr", "FR01", ""),
               received=now - timedelta(hours=5, minutes=12), end="Escalated", level="escalation", verified=False,
               subject="Facture impayée — action requise sous 24 h", display="Contoso Comptabilité",
               body="Bonjour,\n\nVotre facture est impayée. Ouvrez la pièce jointe et activez les macros pour régulariser : "
                    "http://185.23.41.7/pay\n\nService facturation",
               attachments=[Attachment(name="facture_2026.pdf.exe", content_type="application/octet-stream", size_bytes=482304,
                                       text="MZ binary executable")],
               findings_spec=[{"type": "safety", "severity": "critical", "raised_by": "intake-triage",
                               "message": "Malicious attachment detected in attachment:facture_2026.pdf.exe: \"facture_2026.pdf.exe\"",
                               "data": {"category": "malicious-attachment", "detector": "heuristics"}},
                              {"type": "safety", "severity": "high", "raised_by": "intake-triage",
                               "message": "Suspicious link detected in body: \"http://185.23.41.7\"",
                               "data": {"category": "suspicious-link", "detector": "heuristics"}}])
    r.lines = []
    r.value = None
    store.requests[r.request_id] = r
    seq += 1
    r = _build(rng, seq=seq, rtype="sales-order", cust=CUSTOMERS[2], received=now - timedelta(hours=1, minutes=40), end="Failed",
               level="autonomous", lines_spec=[(p["VLT-ID40-30"], 36), (p["KBL-ICTA-20-100"], 40)])
    store.requests[r.request_id] = r
    store.seq = seq
    # audit trail, chronological
    for req in sorted(store.requests.values(), key=lambda x: x.received_at):
        audit.append(actor_type="system", actor_id="channel-gateway", action="request.received", request_id=req.request_id,
                     detail=f"{req.channel} from {req.message.from_}: {req.subject}"[:300], at=req.received_at,
                     inputs={"channel": req.channel, "profile": req.profile_id, "policyHash": req.versions.policy_hash})
        for tr in req.transitions[1:]:
            audit.append(actor_type="human" if "@" in tr.actor_id else "agent", actor_id=tr.actor_id, action="state.transition",
                         detail=f"{tr.from_} → {tr.to}", reason=tr.reason, request_id=req.request_id, at=tr.at)
        for d in req.decisions:
            audit.append(actor_type=d.actor_type, actor_id=d.actor_id, action=f"decision.{d.action}", reason=d.reason,
                         request_id=req.request_id, at=d.at)
    # a few historical agent errors (recovered by retries) for realistic monitoring
    for agent_id, n in (("extraction", 3), ("sourcing-reallocation", 1), ("communication", 1), ("context", 2)):
        m = store.metrics[agent_id]
        for _ in range(n):
            m.calls += 1
            m.errors += 1
    for m in store.metrics.values():
        m.recent.clear()
        m.recent.extend([True] * 10)
