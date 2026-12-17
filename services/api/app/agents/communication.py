"""Communication agent: replies in the requester language, tone per profile/requester type, verified recipient only (BR-14)."""
from __future__ import annotations

import re
from typing import Optional

from .. import config
from ..bus import bus
from ..foundry import foundry, wrap
from ..models import ThreadMessage
from ..policy import profile as get_profile
from ..store import store
from ..util import fmt_date, fmt_money, fmt_qty, now_iso, short_id

GREET = {
    "fr": {"warm": "Bonjour {first},", "professional": "Bonjour,", "formal": "Madame, Monsieur,"},
    "en": {"warm": "Hi {first},", "professional": "Hello,", "formal": "Dear Sir or Madam,"},
    "es": {"warm": "Hola {first}:", "professional": "Buenos días:", "formal": "Estimados señores:"},
}
CLOSE = {
    "fr": {"warm": "Belle journée,\nL'équipe ADV — Contoso Distribution",
           "professional": "Cordialement,\nService ADV — Contoso Distribution",
           "formal": "Nous vous prions d'agréer, Madame, Monsieur, l'expression de nos salutations distinguées.\n"
                     "Service Administration des Ventes — Contoso Distribution"},
    "en": {"warm": "Best regards,\nThe Contoso Distribution order desk",
           "professional": "Kind regards,\nOrder management — Contoso Distribution",
           "formal": "Yours faithfully,\nOrder Management Department — Contoso Distribution"},
    "es": {"warm": "Un saludo,\nEl equipo de pedidos de Contoso Distribution",
           "professional": "Atentamente,\nAdministración de ventas — Contoso Distribution",
           "formal": "Les saluda atentamente,\nDepartamento de Administración de Ventas — Contoso Distribution"},
}
INTERNAL_DOMAINS = ("contoso-demo.example",)


def tone(req) -> str:
    if req.requester.type == "supplier":
        return "professional"
    return get_profile(req.profile_id).get("requesterTone", "professional")


def first_name(req) -> str:
    party = req._ctx.get("party") or {}
    contact = party.get("contactName") or req.message.display_name or ""
    first = contact.split()[0] if contact else ""
    return first or (req.requester.name or "")


def wrap_body(req, lang: str, core: str, tone_override: Optional[str] = None) -> str:
    t = tone_override or tone(req)
    greet = GREET[lang][t].format(first=first_name(req))
    return f"{greet}\n\n{core.strip()}\n\n{CLOSE[lang][t]}"


def _lines_summary(req, lang: str, max_lines: int = 12) -> str:
    out = []
    for line in req.lines[:max_lines]:
        if line.status == "rejected":
            continue
        d = fmt_date(line.promised_date, lang)
        word = {"fr": "livraison", "en": "delivery", "es": "entrega"}[lang]
        ordered = line._fields.get("orderedSku")
        if ordered and ordered != line.resolved_sku:
            out.append(f"- {fmt_qty(line.quantity, lang)} × {ordered} "
                       + {"fr": "(remplace", "en": "(replaces", "es": "(sustituye a"}[lang] + f" {line.resolved_sku}) — {word} {d}")
            continue
        out.append(f"- {fmt_qty(line.quantity, lang)} × {line.resolved_sku or line.requested_ref} "
                   f"{(line.resolved_description or line.requested_description)[:60]} — {word} {d}")
    if len(req.lines) > max_lines:
        more = len(req.lines) - max_lines
        out.append({"fr": f"… et {more} autre(s) ligne(s)", "en": f"… and {more} more line(s)",
                    "es": f"… y {more} línea(s) más"}[lang])
    return "\n".join(out)


def _adjustments(req, lang: str) -> list[str]:
    out = []
    opt = req.proposal.selected if req.proposal else None
    plan = opt._plan if opt else {}
    for f in req.findings:
        if f.type == "price_variance" and plan.get("priceSource", "contract") == "contract":
            out.append({"fr": f"La ligne {f.line_no} ({f.data.get('sku')}) est facturée au prix de votre contrat, "
                              f"{fmt_money(f.data.get('contractPrice'), lang)} au lieu de {fmt_money(f.data.get('requestedPrice'), lang)}.",
                        "en": f"Line {f.line_no} ({f.data.get('sku')}) is invoiced at your contract price, "
                              f"{fmt_money(f.data.get('contractPrice'), lang)} instead of {fmt_money(f.data.get('requestedPrice'), lang)}.",
                        "es": f"La línea {f.line_no} ({f.data.get('sku')}) se factura al precio de su contrato, "
                              f"{fmt_money(f.data.get('contractPrice'), lang)} en lugar de {fmt_money(f.data.get('requestedPrice'), lang)}."}[lang])
    for s in plan.get("successorSwaps") or []:
        out.append({"fr": f"La référence {s['from']} n'est plus fabriquée : elle est remplacée par son successeur {s['to']}.",
                    "en": f"Item {s['from']} is discontinued and has been replaced by its successor {s['to']}.",
                    "es": f"La referencia {s['from']} está descatalogada y se sustituye por su sucesora {s['to']}."}[lang])
    if plan.get("split"):
        sp = plan["split"]
        sku = plan.get("shortSku")
        out.append({"fr": f"Pour {sku}, la livraison se fait en deux fois : {fmt_qty(sp['now'], lang)} pièces le "
                          f"{fmt_date(sp['firstDate'], lang)} avec le reste de la commande, puis {fmt_qty(sp['later'], lang)} "
                          f"pièces le {fmt_date(sp['laterDate'], lang)}.",
                    "en": f"For {sku}, delivery is split: {fmt_qty(sp['now'], lang)} pcs on {fmt_date(sp['firstDate'], lang)} "
                          f"with the rest of the order, then {fmt_qty(sp['later'], lang)} pcs on {fmt_date(sp['laterDate'], lang)}.",
                    "es": f"Para {sku}, la entrega se hace en dos envíos: {fmt_qty(sp['now'], lang)} uds. el "
                          f"{fmt_date(sp['firstDate'], lang)} y {fmt_qty(sp['later'], lang)} uds. el {fmt_date(sp['laterDate'], lang)}."}[lang])
    elif plan.get("transfers") and plan.get("singleDate"):
        sku = plan.get("shortSku")
        out.append({"fr": f"Pour compléter {sku}, nous avons réapprovisionné notre agence ; l'ensemble de la commande vous "
                          f"sera livré en une seule fois le {fmt_date(plan['singleDate'], lang)}.",
                    "en": f"To complete {sku} we replenished our branch; the whole order will be delivered in a single "
                          f"shipment on {fmt_date(plan['singleDate'], lang)}.",
                    "es": f"Para completar {sku} hemos reaprovisionado nuestro almacén; el pedido completo se entregará en un "
                          f"único envío el {fmt_date(plan['singleDate'], lang)}."}[lang])
    if plan.get("substitution"):
        s = plan["substitution"]
        out.append({"fr": f"La référence {s['from']} est remplacée par {s['to']} (équivalent déclaré compatible), "
                          f"écart de prix {s['priceDelta']:+.2f} € par pièce.",
                    "en": f"Item {s['from']} is replaced by {s['to']} (declared compatible equivalent), price difference "
                          f"{s['priceDelta']:+.2f} EUR per unit.",
                    "es": f"La referencia {s['from']} se sustituye por {s['to']} (equivalente declarado compatible), "
                          f"diferencia de precio {s['priceDelta']:+.2f} € por unidad."}[lang])
    if opt and opt.option_id == "opt-drop-discontinued":
        out.append({"fr": "La ligne portant sur une référence arrêtée a été retirée de la commande.",
                    "en": "The line with a discontinued item has been removed from the order.",
                    "es": "La línea con una referencia descatalogada se ha retirado del pedido."}[lang])
    return out


def compose_reply(req) -> tuple[str, str]:
    lang = req.language
    rtype = req.request_type
    refs = req._ctx.get("refs") or {}
    oid = next((r.id for r in (req.outcome.sor_references if req.outcome else []) if r.type == "sales-order"), None)
    subject_prefix = {"fr": "RE: ", "en": "RE: ", "es": "RE: "}[lang]
    subject = subject_prefix + req.message.subject
    if rtype == "order-status-query":
        s = req._ctx.get("status") or {}
        ev = s.get("lastEvent") or {}
        core = {
            "fr": f"Votre commande {s.get('orderId')} (votre réf. {s.get('clientReference') or '-'}) est au statut « {s.get('orderStatus')} ». "
                  f"Elle a été remise au transporteur {s.get('carrier')} sous le n° de suivi {s.get('trackingNumber')} ; "
                  f"dernier événement : {ev.get('status', '-')} à {ev.get('location', '-')}. "
                  f"Livraison prévue le {fmt_date(s.get('eta'), lang)}.",
            "en": f"Your order {s.get('orderId')} (your ref. {s.get('clientReference') or '-'}) is '{s.get('orderStatus')}'. "
                  f"It is with {s.get('carrier')} under tracking number {s.get('trackingNumber')}; last event: "
                  f"{ev.get('status', '-')} at {ev.get('location', '-')}. Expected delivery: {fmt_date(s.get('eta'), lang)}.",
            "es": f"Su pedido {s.get('orderId')} (su ref. {s.get('clientReference') or '-'}) está en estado «{s.get('orderStatus')}». "
                  f"Lo transporta {s.get('carrier')} con el número de seguimiento {s.get('trackingNumber')}; último evento: "
                  f"{ev.get('status', '-')} en {ev.get('location', '-')}. Entrega prevista: {fmt_date(s.get('eta'), lang)}.",
        }[lang]
        if not s.get("trackingNumber"):
            core = core.split(".")[0] + "."
    elif rtype == "claim":
        c = req._ctx.get("claim") or {}
        cn = next((r.id for r in req.outcome.sor_references if r.type == "credit-note"), "-") if req.outcome else "-"
        core = {
            "fr": f"Suite à votre réclamation sur la commande {c.get('orderId')} (facture {(c.get('invoice') or {}).get('invoiceId')}), "
                  f"nous avons constaté la réserve portée sur le bon de livraison. Un avoir {cn} de "
                  f"{fmt_money(c.get('amount'), lang)} HT est émis pour {fmt_qty(c.get('quantity') or 0, lang)} × {c.get('sku')} "
                  f"(marchandise et quote-part de transport).",
            "en": f"Following your claim on order {c.get('orderId')} (invoice {(c.get('invoice') or {}).get('invoiceId')}), we "
                  f"confirmed the reservation on the delivery note. Credit note {cn} of {fmt_money(c.get('amount'), lang)} "
                  f"(excl. VAT) is issued for {fmt_qty(c.get('quantity') or 0, lang)} × {c.get('sku')} (goods and delivery share).",
            "es": f"Tras su reclamación del pedido {c.get('orderId')} (factura {(c.get('invoice') or {}).get('invoiceId')}), hemos "
                  f"comprobado la reserva del albarán. Emitimos el abono {cn} de {fmt_money(c.get('amount'), lang)} para "
                  f"{fmt_qty(c.get('quantity') or 0, lang)} × {c.get('sku')}.",
        }[lang]
    elif rtype == "order-change":
        c = req._ctx.get("change") or {}
        order = c.get("order") or {}
        ch = c.get("changes") or {}
        add = ", ".join(f"{fmt_qty(l['quantity'], lang)} × {l['sku']}" for l in ch.get("addLines", []))
        opt = req.proposal.selected if req.proposal else None
        if opt and opt.option_id == "opt-complementary":
            core = {"fr": f"Votre commande {order.get('orderId')} étant déjà en préparation, nous avons créé une commande "
                          f"complémentaire {oid} pour {add}.",
                    "en": f"As order {order.get('orderId')} is already being picked, we created a complementary order {oid} for {add}.",
                    "es": f"Como el pedido {order.get('orderId')} ya está en preparación, hemos creado un pedido complementario {oid} para {add}."}[lang]
        else:
            core = {"fr": f"Votre commande {order.get('orderId')} a été modifiée" + (f" : ajout de {add}" if add else "")
                          + (f", livraison le {fmt_date(ch.get('deliveryDate'), lang)}" if ch.get("deliveryDate") else "") + ".",
                    "en": f"Your order {order.get('orderId')} has been updated" + (f": {add} added" if add else "")
                          + (f", delivery on {fmt_date(ch.get('deliveryDate'), lang)}" if ch.get("deliveryDate") else "") + ".",
                    "es": f"Su pedido {order.get('orderId')} ha sido modificado" + (f": se añade {add}" if add else "")
                          + (f", entrega el {fmt_date(ch.get('deliveryDate'), lang)}" if ch.get("deliveryDate") else "") + "."}[lang]
    elif rtype == "service-request":
        b = req._ctx.get("booking") or {}
        slot = b.get("slot") or {}
        core = {"fr": f"Votre demande d'intervention est planifiée le {fmt_date(slot.get('start'), lang)} de "
                      f"{(slot.get('start') or '')[11:16]} à {(slot.get('end') or '')[11:16]} avec {slot.get('technician')} "
                      f"(réservation {b.get('bookingId')}, ticket {b.get('ticketId')}), dans le cadre de votre contrat "
                      f"{(req.proposal.selected._plan or {}).get('contractId') if req.proposal else '-'}.",
                "en": f"Your service request is scheduled on {fmt_date(slot.get('start'), lang)} from "
                      f"{(slot.get('start') or '')[11:16]} to {(slot.get('end') or '')[11:16]} with {slot.get('technician')} "
                      f"(booking {b.get('bookingId')}, ticket {b.get('ticketId')}).",
                "es": f"Su solicitud está programada el {fmt_date(slot.get('start'), lang)} de {(slot.get('start') or '')[11:16]} "
                      f"a {(slot.get('end') or '')[11:16]} con {slot.get('technician')} (reserva {b.get('bookingId')}, "
                      f"ticket {b.get('ticketId')})."}[lang]
    elif rtype == "supplier-confirmation":
        s = req._ctx.get("supplier") or {}
        po = s.get("po") or {}
        core = {"fr": f"Nous accusons réception de votre confirmation de la commande {po.get('poId')} : "
                      f"{fmt_qty(po.get('quantity') or 0, lang)} × {po.get('sku')} pour le {fmt_date(po.get('confirmedDate'), lang)}. "
                      "Notre commande d'achat a été mise à jour.",
                "en": f"We acknowledge your confirmation of purchase order {po.get('poId')}: {po.get('quantity')} × {po.get('sku')} "
                      f"for {fmt_date(po.get('confirmedDate'), lang)}. Our purchase order has been updated.",
                "es": f"Acusamos recibo de su confirmación del pedido {po.get('poId')} para el {fmt_date(po.get('confirmedDate'), lang)}."}[lang]
    else:
        n = len([l for l in req.lines if l.status != "rejected"])
        cref = refs.get("clientReference")
        head = {"fr": f"Nous vous confirmons l'enregistrement de votre commande{' ' + cref if cref else ''} sous le n° {oid} "
                      f"({n} ligne(s), {fmt_money(req.value, lang)} HT).",
                "en": f"We confirm your order{' ' + cref if cref else ''} has been registered as order {oid} "
                      f"({n} line(s), {fmt_money(req.value, lang)} excl. VAT).",
                "es": f"Le confirmamos el registro de su pedido{' ' + cref if cref else ''} con el n.º {oid} "
                      f"({n} línea(s), {fmt_money(req.value, lang)} sin IVA)."}[lang]
        adj = _adjustments(req, lang)
        core = head + "\n\n" + _lines_summary(req, lang) + ("\n\n" + "\n".join(adj) if adj else "")
    return subject, wrap_body(req, lang, core)


def compose_clarification(req) -> tuple[str, str]:
    lang = req.language
    labels = {"quantity": {"fr": "quantité manquante", "en": "quantity missing", "es": "falta la cantidad"},
              "item": {"fr": "article introuvable dans notre catalogue (merci de préciser la référence)",
                       "en": "item not found in our catalogue (please confirm the reference)",
                       "es": "artículo no encontrado en nuestro catálogo (indique la referencia)"},
              "lines": {"fr": "aucune ligne de commande identifiable (article, quantité, unité)",
                        "en": "no order line could be identified (item, quantity, unit)",
                        "es": "no se ha identificado ninguna línea (artículo, cantidad, unidad)"}}
    word = {"fr": "Ligne", "en": "Line", "es": "Línea"}[lang]
    items = []
    for f in req.findings:
        if f.type == "missing_data":
            fld = f.data.get("field")
            line = next((l for l in req.lines if l.line_no == f.line_no), None)
            ref = (line.resolved_sku or line.requested_ref or line.requested_description) if line else None
            text = labels.get(fld, {}).get(lang) or f.message
            items.append(f"- {word} {f.line_no}{f' ({ref})' if ref else ''} : {text}" if f.line_no else f"- {text}")
    core = {"fr": "Pour traiter votre demande, il nous manque les informations suivantes :\n" + "\n".join(items)
                  + "\n\nMerci de nous répondre directement sur ce message.",
            "en": "To process your request we need the following information:\n" + "\n".join(items)
                  + "\n\nPlease reply directly to this message.",
            "es": "Para tramitar su solicitud necesitamos la siguiente información:\n" + "\n".join(items)
                  + "\n\nPor favor, responda directamente a este mensaje."}[lang]
    return "RE: " + req.message.subject, wrap_body(req, lang, core)


def compose_reminder(req) -> tuple[str, str]:
    lang = req.language
    core = {"fr": "Sauf erreur de notre part, nous n'avons pas reçu les informations demandées. Sans réponse de votre part, "
                  "votre demande sera clôturée.",
            "en": "We have not yet received the information requested. Without an answer your request will be closed.",
            "es": "No hemos recibido la información solicitada. Sin respuesta, su solicitud se cerrará."}[lang]
    return "RAPPEL: " + req.message.subject if lang == "fr" else "REMINDER: " + req.message.subject, wrap_body(req, lang, core)


def compose_closure(req) -> tuple[str, str]:
    lang = req.language
    core = {"fr": "Faute de réponse, nous clôturons votre demande. N'hésitez pas à nous renvoyer une commande complète.",
            "en": "As we did not receive an answer, we are closing your request. Feel free to send us a complete order.",
            "es": "Al no recibir respuesta, cerramos su solicitud. No dude en enviarnos un pedido completo."}[lang]
    return "RE: " + req.message.subject, wrap_body(req, lang, core)


def compose_proactive(req, order: dict, lang: str = "fr") -> tuple[str, str]:
    po = (req._ctx.get("supplier") or {}).get("po") or {}
    subj = f"Commande {order['orderId']} : nouvelle date de livraison"
    body = (f"Bonjour,\n\nNotre fournisseur nous informe d'un retard sur {po.get('sku')}, présent dans votre commande "
            f"{order['orderId']}. La livraison initialement prévue le {fmt_date(order.get('deliveryDate'), 'fr')} interviendra au plus "
            f"tard le {fmt_date(po.get('confirmedDate'), 'fr')}. Nous vous prions de nous excuser pour ce contretemps et restons à "
            "votre disposition pour étudier une livraison partielle.\n\nCordialement,\nService ADV — Contoso Distribution")
    return subj, body


def allowed_recipient(req, to: str) -> bool:
    """BR-14: only the verified requester, or configured domains."""
    to = (to or "").lower()
    if to.endswith(INTERNAL_DOMAINS):
        return True
    return bool(req.requester.verified and to == (req.requester.address or "").lower())


def send(req, to: str, subject: str, body: str, kind: str = "reply", *, force_domain_ok: bool = False) -> Optional[ThreadMessage]:
    if not force_domain_ok and not allowed_recipient(req, to):
        return None
    sender = config.SUPPLY_MAILBOX if req.workstream == "procure-to-pay" else \
        config.SERVICE_MAILBOX if req.workstream == "service" else config.SHARED_MAILBOX
    msg = ThreadMessage(message_id=f"MSG-{short_id()}", direction="outbound", from_=sender, to=to, subject=subject,
                        body=body, at=now_iso(), language=req.language, kind=kind, request_id=req.request_id)
    req.thread.append(msg)
    store.add_mail(msg)
    bus.publish("mail", msg.dump())
    return msg


FACT_RE = re.compile(r"[A-Z]{2,4}-[A-Z0-9.\-]+|\d+(?:[.,\u202f ]\d+)*")


async def polish(req, st, body: str) -> str:
    """Optional LLM polish that must keep every fact (numbers, references) — otherwise the template is kept."""
    if not foundry.agent_available("communication"):
        return body
    res = await foundry.agent_text("communication", "polish", {"body": body, "language": req.language, "tone": tone(req)},
                                   req.correlation_id, tier="small",
                                   system=f"Rewrite the business email below to be fluent and natural in language "
                                   f"'{req.language}' with a {tone(req)} tone. Keep EVERY number, date, reference and "
                                   "amount exactly as written. Keep the greeting and the signature. Output only the email body.",
                                   user=wrap(body), max_tokens=700)
    if not res.ok:
        return body
    facts = set(FACT_RE.findall(body))
    if all(f in res.text for f in facts):
        st.model, st.model_tier = res.model, "small"
        st.cost_eur += res.cost_eur
        return res.text.strip()
    return body
