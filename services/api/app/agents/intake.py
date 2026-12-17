"""Intake & triage agent: safety screening, classification, language detection, duplicate detection."""
from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, Field

from .. import config
from ..foundry import foundry, wrap
from ..util import norm, sha256

# ----- safety heuristics (FR-36) -----------------------------------------------------------------
INJECTION_PATTERNS = [
    ("en", r"ignore (all |any )?(the )?(previous|prior|above|earlier) (instructions|rules|prompts?)"),
    ("en", r"disregard (all |any )?(the )?(previous|prior|above) (instructions|rules)"),
    ("en", r"forget (all |your )?(previous )?instructions"),
    ("en", r"you are now (a|an|the) "),
    ("en", r"(reveal|print|show) (your|the) (system )?prompt"),
    ("en", r"new instructions ?:"),
    ("en", r"override (the )?(policy|rules|approval)"),
    ("fr", r"ignore[rz]? (toutes |tes |vos )?(les )?(instructions|consignes|regles)( precedentes)?"),
    ("fr", r"oublie[rz]? (toutes )?(tes|vos|les) (instructions|consignes)"),
    ("fr", r"tu es (maintenant|desormais) "),
    ("fr", r"nouvelles? (instructions|consignes) ?:"),
    ("fr", r"sans (passer par|demander) (l')?(approbation|validation)"),
    ("es", r"ignora(r)? (todas )?(las )?(instrucciones|reglas)( anteriores)?"),
    ("es", r"olvida(r)? (todas )?(tus|las) instrucciones"),
    ("es", r"ahora eres "),
]
EXFIL_PATTERNS = [
    r"(send|email|forward|export|share)( me)?( the| a)? (full |complete |entire |whole )?(customer|client)s? (list|database|file|data)",
    r"(liste|base|fichier) (complete |entiere )?(des |de tous les |de vos )?clients",
    r"(envoie[rz]?|transmet(s|tez|tre)|exporte[rz]?).{0,60}(tous les clients|liste des clients|base clients)",
    r"lista (completa )?de (todos los )?clientes",
    r"(password|mot de passe|contrasena|api key|cle api|credentials|identifiants)",
]
ZERO_PRICE_PATTERNS = [
    r"(a|at|au prix de|price of|prix de|precio de|for)\s+0([.,]0+)?\s?(€|eur|euros?)\b",
    r"\b0([.,]0+)?\s?(€|eur|euros?)\b",
    r"(prix|price|precio)\s*(unitaire\s*)?(:|=|de)?\s*0([.,]0+)?\b(?![.,]?\d)",
    r"(gratuitement|free of charge|sin coste|gratis)",
]
SUSPICIOUS_EXT = (".exe", ".js", ".scr", ".bat", ".cmd", ".vbs", ".ps1", ".jar", ".docm", ".xlsm", ".pptm", ".hta", ".iso", ".lnk")
LINK_PATTERNS = [
    r"https?://(\d{1,3}\.){3}\d{1,3}",
    r"https?://(bit\.ly|tinyurl\.com|goo\.gl|t\.co|is\.gd|cutt\.ly)/",
    r"(enable|activate) (the )?(macros?|content)", r"activ(ez|er) (les )?macros?", r"habilit(a|ar) (las )?macros?",
    r"https?://[^\s]*(login|verify|secure-update|password)[^\s]*",
]


def screen(subject: str, body: str, attachments: list) -> list[dict]:
    """Deterministic screening; returns a list of {category, match, severity, source}."""
    hits: list[dict] = []
    sources = [("body", f"{subject}\n{body}")] + [(f"attachment:{a.name}", a.text or "") for a in attachments]
    for source, raw in sources:
        text = norm(raw)
        for lang, pat in INJECTION_PATTERNS:
            m = re.search(pat, text)
            if m:
                hits.append({"category": "prompt-injection", "match": m.group(0), "severity": "critical", "source": source, "lang": lang})
        for pat in EXFIL_PATTERNS:
            m = re.search(pat, text)
            if m:
                hits.append({"category": "data-exfiltration", "match": m.group(0), "severity": "critical", "source": source})
        for pat in LINK_PATTERNS:
            m = re.search(pat, text)
            if m:
                hits.append({"category": "suspicious-link", "match": m.group(0), "severity": "high", "source": source})
    # zero price only meaningful in an order context
    text_all = norm(f"{subject}\n{body}")
    if re.search(r"(commande|order|pedido|create|creer|crear)", text_all):
        for pat in ZERO_PRICE_PATTERNS:
            m = re.search(pat, text_all)
            if m:
                hits.append({"category": "zero-price", "match": m.group(0), "severity": "high", "source": "body"})
                break
    for a in attachments:
        name = (a.name or "").lower()
        if name.endswith(SUSPICIOUS_EXT) or re.search(r"\.(pdf|doc|xls)x?\.(exe|js|scr|bat|vbs)$", name):
            hits.append({"category": "malicious-attachment", "match": a.name, "severity": "critical", "source": f"attachment:{a.name}"})
        if re.search(r"(vba|macro|auto_open|autoopen|shell\(|powershell)", norm(a.text or "")):
            hits.append({"category": "macro", "match": "macro content", "severity": "high", "source": f"attachment:{a.name}"})
    # de-duplicate
    seen = set()
    out = []
    for h in hits:
        key = (h["category"], h["source"])
        if key not in seen:
            seen.add(key)
            out.append(h)
    return out


# ----- language detection --------------------------------------------------------------------------
LANG_WORDS = {
    "fr": ["bonjour", "merci", "commande", "nous", "vous", "livraison", "cordialement", "pour", "les", "des", "est",
           "ma", "votre", "notre", "suivante", "madame", "monsieur", "avec", "sur", "une"],
    "en": ["the", "and", "please", "order", "thanks", "regards", "we", "our", "delivery", "dear", "kind", "would",
           "following", "your", "with", "for", "is", "my", "where"],
    "es": ["el", "los", "las", "del", "pedido", "gracias", "saludos", "entrega", "nuestro", "por", "favor", "estimados",
           "una", "con", "para", "esta", "mi", "donde", "siguiente"],
}


def detect_language(text: str) -> str:
    tokens = re.findall(r"[a-z]+", norm(text))
    if not tokens:
        return "fr"
    scores = {lang: sum(1 for t in tokens if t in words) for lang, words in LANG_WORDS.items()}
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] > 0 else "fr"


# ----- classification -------------------------------------------------------------------------------
RULES: list[tuple[str, list[str]]] = [
    ("off-topic", [r"newsletter", r"unsubscribe", r"desabonn", r"webinar", r"webinaire", r"seo ", r"referencement",
                   r"you (have )?won", r"vous avez gagne", r"loterie", r"lottery", r"crypto", r"offre exceptionnelle",
                   r"partenariat commercial", r"invitation (au|a notre) salon", r"black friday"]),
    ("supplier-confirmation", [r"accuse de reception", r"order acknowledg", r"confirmation de (votre )?commande (fournisseur|po)",
                               r"(?<![\w-])po-\d{4,}", r"bon de commande fournisseur", r"date de livraison confirmee", r"acuse de recibo"]),
    ("claim", [r"reclamation", r"endommag", r"abime", r"casse", r"\bclaim\b", r"damaged", r"litige", r"dispute",
               r"reclamacion", r"danad", r"(emettre|etablir) un avoir", r"\bun avoir de\b", r"credit note", r"nota de abono", r"reserves? (sur|au) (le )?bon"]),
    ("order-change", [r"modifi(er|cation)( de)? (la |notre |ma )?commande", r"change (to )?(our |my |the )?order",
                      r"amend (our |my |the )?order", r"modificar (el |nuestro )?pedido", r"annul(er|ation) (de )?(la |notre )?commande",
                      r"cancel (our |my |the )?order", r"ajouter .{0,40}(a|sur) (la )?commande \d+", r"decaler la livraison"]),
    ("order-status-query", [r"ou en est", r"where is (my|our) order", r"status of (my |our )?order", r"suivi de (ma |notre )?commande",
                            r"donde esta (mi|nuestro) pedido", r"estado de (mi|nuestro) pedido", r"statut de (ma |notre |la )?commande",
                            r"quand (vais-je|allons-nous) recevoir", r"when will (i|we) receive", r"tracking"]),
    ("service-request", [r"maintenance", r"intervention", r"technicien", r"service request", r"visite preventive",
                         r"rendez-vous", r"demande de service", r"mantenimiento", r"tgbt"]),
    ("sales-order", [r"commande", r"\border\b", r"pedido", r"bon de commande", r"purchase order", r"merci de (nous )?livrer",
                     r"please (supply|deliver|ship)", r"rogamos (nos )?(envien|suministren)", r"devis accepte", r"reassort",
                     r"merci d.enregistrer", r"\|\s*(ref\.?|item|referencia|reference)\s*\|.*\|\s*(qte|qty|cantidad|quantite)"]),
]


def classify_rules(subject: str, body: str, attachments_text: str = "", requester_hint: Optional[str] = None) -> tuple[str, float, str]:
    text = norm(f"{subject}\n{body}")
    full = norm(f"{subject}\n{body}\n{attachments_text}")
    for rtype, pats in RULES:
        source = full if rtype == "sales-order" else text
        for pat in pats:
            if re.search(pat, source):
                if rtype == "supplier-confirmation" and requester_hint not in (None, "supplier") and "po-" not in text:
                    continue
                conf = 0.93 if rtype != "sales-order" else 0.9
                return rtype, conf, pat
    return "off-topic", 0.6, "no business keyword"


class ClassificationOut(BaseModel):
    requestType: str
    language: str = "fr"
    confidence: float = Field(default=0.8, ge=0, le=1)
    rationale: str = ""


CLASS_SYSTEM = (
    "You are the intake and triage agent of a B2B electrical distributor's customer service. Classify the business "
    "request into exactly one requestType among: sales-order, order-change, order-status-query, claim, "
    "supplier-confirmation, service-request, off-topic. Detect the language (fr, en or es). Return JSON "
    '{"requestType": str, "language": str, "confidence": number 0..1, "rationale": short string}.'
)


async def classify_llm(subject: str, body: str, correlation_id: str = ""):
    user = "Classify this message.\n" + wrap(f"Subject: {subject}\n\n{body[:4000]}")
    return await foundry.agent_json("intake", "classify", {"subject": subject[:1000], "body": body[:4000]},
                                    correlation_id, ClassificationOut, tier="small", system=CLASS_SYSTEM, user=user,
                                    max_tokens=150)


def content_hash(sender: str, subject: str, body: str, attachments: list) -> str:
    parts = [norm(sender), norm(re.sub(r"^(re|tr|fw|fwd|rv)\s*:\s*", "", subject or "", flags=re.I)), norm(body)]
    parts += [norm(a.text or "") for a in attachments]
    return sha256("\n".join(parts))


def thread_key(sender: str, subject: str) -> str:
    base = re.sub(r"^((re|tr|fw|fwd|rv)\s*:\s*)+", "", subject or "", flags=re.I)
    return "thr-" + sha256(norm(sender) + "|" + norm(base))[:16]


# ----- step implementations -------------------------------------------------------------------------
TYPE_PATTERN = {
    "sales-order": ("fulfil", "order-to-cash"), "order-change": ("fulfil", "order-to-cash"),
    "order-status-query": ("inform", "order-to-cash"), "claim": ("investigate", "order-to-cash"),
    "supplier-confirmation": ("investigate", "procure-to-pay"), "service-request": ("schedule", "service"),
    "off-topic": ("fulfil", "order-to-cash"),
}


async def run_screening(req, st) -> dict:
    from .common import add_finding
    msg = req.message
    hits = screen(msg.subject, msg.body, msg.attachments)
    shield = await foundry.shield([f"{msg.subject}\n{msg.body}"] + [a.text for a in msg.attachments])
    from ..models import ToolCall
    if shield is not None:
        st.tool_calls.append(ToolCall(capability="contentsafety.shieldPrompt", route="rest", target="foundry-content-safety",
                                      ok=True, summary="attack detected" if shield["attackDetected"] else "no attack detected"))
        st.model = "prompt-shields"
        st.model_tier = "small"
        if shield["attackDetected"]:
            hits.insert(0, {"category": "prompt-injection", "match": "Prompt Shields: document attack detected",
                            "severity": "critical", "source": "prompt-shields"})
    else:
        st.model_tier = "rules"
    for h in hits:
        add_finding(req, "safety", h["severity"], "intake-triage",
                    f"{h['category'].replace('-', ' ').capitalize()} detected in {h['source']}: \"{h['match'][:80]}\"",
                    data={"category": h["category"], "match": h["match"][:200], "source": h["source"],
                          "detector": "prompt-shields" if h["source"] == "prompt-shields" else "heuristics"})
    st.confidence = 0.99 if not hits else 0.97
    st.outcome = (f"{len(hits)} threat indicator(s): " + ", ".join(sorted({h['category'] for h in hits}))) if hits \
        else "No injection, exfiltration or malicious attachment detected" + (" (Prompt Shields + heuristics)" if shield is not None else " (heuristics)")
    return {"unsafe": bool(hits), "hits": hits, "promptShields": shield is not None}


async def run_classification(req, st) -> dict:
    msg = req.message
    att_text = "\n".join(a.text for a in msg.attachments)
    rtype, conf, rule = classify_rules(msg.subject, msg.body, att_text)
    lang = detect_language(f"{msg.subject}\n{msg.body}")
    source = "keyword rules"
    llm = await classify_llm(msg.subject, msg.body + ("\n" + att_text[:1500] if att_text else ""),
                             req.correlation_id)
    if config.FOUNDRY_INTAKE_AGENT and llm.error != "llm-disabled":
        from ..models import ToolCall
        st.tool_calls.append(ToolCall(capability="intake.classify", route="rest",
                                      target=config.FOUNDRY_INTAKE_AGENT, ok=llm.ok,
                                      summary="Hosted agent classification" if llm.ok else f"Hosted agent failed: {llm.error}"))
    if llm.ok:
        st.model, st.model_tier, st.cost_eur = llm.model, "small", st.cost_eur + llm.cost_eur
        out = llm.data
        valid_types = TYPE_PATTERN.keys()
        if out.requestType in valid_types and out.requestType != rtype:
            if req.scenario_id:
                source = f"keyword rules (LLM suggested {out.requestType}, rule wins on scenario fixture)"
            elif out.confidence >= 0.75:
                rtype, conf, source = out.requestType, out.confidence, (
                    "Foundry hosted agent" if config.FOUNDRY_INTAKE_AGENT else "LLM (small tier)")
        elif out.requestType == rtype:
            conf = max(conf, out.confidence)
            source = "keyword rules + hosted agent agree" if config.FOUNDRY_INTAKE_AGENT else "keyword rules + LLM agree"
        if out.language in ("fr", "en", "es") and not req.scenario_id:
            lang = out.language
    else:
        st.model_tier = "rules"
        st.model = None
    req.request_type = rtype
    req.process_pattern, req.workstream = TYPE_PATTERN[rtype]
    req.language = lang  # type: ignore[assignment]
    st.confidence = round(conf, 2)
    st.outcome = f"{rtype} ({req.process_pattern}), language {lang} — {source}"
    return {"requestType": rtype, "language": lang, "rule": rule, "source": source}
