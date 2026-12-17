"""Extraction agent: per-line extraction with per-field confidence, reconciled with the catalogue."""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

from pydantic import BaseModel, Field

from ..foundry import foundry, wrap
from ..util import norm

SKU_RE = re.compile(r"\b([A-Z]{3}-[A-Z0-9]+(?:[-.][A-Z0-9]+)*)\b")
EXCLUDED_PREFIX = {"REQ", "INV", "SVC", "PDF", "CMD", "BDC", "TVA", "SAS", "EUR"}
EAN_RE = re.compile(r"\b(\d{13})\b")
DATE_RE = re.compile(r"\b(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})\b|\b(\d{4})-(\d{2})-(\d{2})\b")

HEADER_KEYS = {
    "ref": ["ref", "reference", "referencia", "article", "code", "sku", "item", "codigo"],
    "desc": ["designation", "description", "descripcion", "libelle", "producto", "product"],
    "qty": ["qte", "quantite", "qty", "quantity", "cantidad", "cant", "quant"],
    "price": ["prix", "price", "precio", "p.u", "pu ht", "unit price"],
    "date": ["date", "fecha", "delai", "delivery", "livraison", "entrega", "souhaitee"],
    "ean": ["ean", "gtin"],
    "unit": ["unite", "unit", "unidad", "uom", "u."],
    "lineno": ["#", "n°", "no", "ligne", "line", "linea", "pos"],
}
UNIT_SYNONYMS = {
    "PCE": {"pce", "pc", "pcs", "u", "un", "unite", "unites", "unit", "units", "ea", "piece", "pieces", "uds", "ud", "unidad",
            "unidades", "pz"},
    "ROL": {"rol", "rouleau", "rouleaux", "couronne", "couronnes", "roll", "rolls", "rollo", "rollos", "bobine", "bobinas"},
    "M": {"m", "ml", "metre", "metres", "meter", "meters", "metro", "metros"},
    "PACK": {"carton", "cartons", "boite", "boites", "box", "boxes", "caja", "cajas", "ctn", "bte", "pack", "lot"},
}
CLIENT_REF_RE = re.compile(
    r"(?:notre r[ée]f[ée]rence|notre r[ée]f\.?|our reference|our ref\.?|po number|nuestra referencia|ref(?:\.|erencia)? pedido|"
    r"r[ée]f[ée]rence commande|bon de commande n[°o]?|purchase order n[°o]?|pedido n[°ºo]?)\s*[:#]?\s*([A-Z0-9][A-Z0-9\-/_.]{3,})",
    re.I)


def parse_number(raw: str, kind: str = "qty") -> Optional[float]:
    if raw is None:
        return None
    s = str(raw).strip().replace("\u202f", " ").replace("\u00a0", " ")
    s = re.sub(r"[€$]|eur(os)?", "", s, flags=re.I).strip()
    if not s or s in ("-", "—", "–"):
        return None
    m = re.search(r"\d[\d\s.,]*", s)
    if not m:
        return None
    s = m.group(0).strip().replace(" ", "")
    if kind == "qty":
        # thousand separators: 1.000 / 1,000 / 1 000
        if re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):
            s = re.sub(r"[.,]", "", s)
        s = s.replace(",", ".")
    else:
        if "," in s and "." in s:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        else:
            s = s.replace(",", ".")
    s = s.rstrip(".")
    try:
        return float(s)
    except ValueError:
        return None


def parse_date(raw: str) -> Optional[str]:
    if not raw:
        return None
    m = DATE_RE.search(raw)
    if not m:
        return None
    try:
        if m.group(4):
            return date(int(m.group(4)), int(m.group(5)), int(m.group(6))).isoformat()
        d, mth, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000
        return date(y, mth, d).isoformat()
    except ValueError:
        return None


def _find_sku(text: str) -> Optional[str]:
    for m in SKU_RE.finditer(text or ""):
        if m.group(1).split("-")[0] not in EXCLUDED_PREFIX:
            return m.group(1)
    return None


def _map_header(cells: list[str]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for idx, cell in enumerate(cells):
        c = norm(cell).strip(" .:")
        for key, words in HEADER_KEYS.items():
            if key in mapping:
                continue
            if any(c == w or c.startswith(w) or (len(w) > 3 and w in c) for w in words):
                mapping[key] = idx
                break
    return mapping


def _split_row(line: str) -> Optional[list[str]]:
    if line.count("|") >= 2:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        return cells
    if line.count(";") >= 2:
        return [c.strip() for c in line.split(";")]
    if line.count("\t") >= 2:
        return [c.strip() for c in line.split("\t")]
    return None


def _row_to_line(cells: list[str], mapping: dict[str, int], source: str, base_conf: float) -> Optional[dict]:
    def cell(key: str) -> str:
        i = mapping.get(key)
        return cells[i] if i is not None and i < len(cells) else ""

    ref = cell("ref").strip() or None
    if ref and not SKU_RE.fullmatch(ref):
        ref = _find_sku(ref) or ref
    desc = cell("desc").strip()
    qty = parse_number(cell("qty"), "qty")
    if ref is None and not desc:
        return None
    if qty is None and not ref:
        return None
    price = parse_number(cell("price"), "price")
    ean = None
    if "ean" in mapping:
        m = EAN_RE.search(cell("ean"))
        ean = m.group(1) if m else None
    unit_raw = cell("unit").strip()
    dt = parse_date(cell("date"))
    conf = {"ref": base_conf if ref else 0.0, "description": base_conf - 0.02 if desc else 0.0,
            "quantity": base_conf if qty is not None else 0.0, "unit": base_conf - 0.01 if unit_raw else 0.85,
            "price": base_conf - 0.01 if price is not None else None, "date": base_conf - 0.02 if dt else None}
    return {"ref": ref, "ean": ean, "description": desc, "quantity": qty, "unit": unit_raw, "price": price, "date": dt,
            "conf": conf, "source": source}


QTY_X_RE = re.compile(r"(?<![\w.-])(\d[\d\s.,]*)\s*(?:x|×|\*)\s+", re.I)
QTY_UNIT_RE = re.compile(r"(?<![\w.-])(\d[\d .,]*)\s*(pce|pcs|pc|u|unites?|unités?|rouleaux|couronnes?|rolls?|rollos?|unidades|uds|pieces?)\b", re.I)
PRICE_RE = re.compile(r"(?:@|à|a|at|al precio de|au prix de|prix|price|precio)\s*:?\s*(\d+(?:[.,]\d{1,3})?)\s*(?:€|eur)", re.I)
PRICE_ALT_RE = re.compile(r"(\d+[.,]\d{2})\s*(?:€|eur)(?:\s*(?:ht|hors taxe|/u|/unité|/unit|la pi[eè]ce))?", re.I)


def _free_line(line: str, source: str) -> Optional[dict]:
    ref = _find_sku(line)
    if not ref:
        return None
    qty = None
    m = QTY_X_RE.search(line)
    if m:
        qty = parse_number(m.group(1), "qty")
    if qty is None:
        m2 = QTY_UNIT_RE.search(line)
        if m2:
            qty = parse_number(m2.group(1), "qty")
    if qty is None:
        return None  # a reference without a quantity (e.g. "our reference: ABC-2026-1234") is not an order line
    unit = ""
    m3 = QTY_UNIT_RE.search(line)
    if m3:
        unit = m3.group(2)
    price = None
    pm = PRICE_RE.search(line) or PRICE_ALT_RE.search(line)
    if pm:
        price = parse_number(pm.group(1), "price")
    after = line.split(ref, 1)[1] if ref in line else ""
    desc = re.split(r"(?:@| à \d| at \d| au prix| al precio|\d+[.,]\d{2}\s*(?:€|eur)|—|–| - livr| pour le | for )", after, maxsplit=1)[0]
    desc = desc.strip(" -:,()")
    dt = parse_date(line)
    conf = {"ref": 0.97, "description": 0.93 if desc else None, "quantity": 0.95 if qty is not None else 0.0,
            "unit": 0.93 if unit else None, "price": 0.93 if price is not None else None, "date": 0.93 if dt else None}
    return {"ref": ref, "ean": None, "description": desc, "quantity": qty, "unit": unit, "price": price, "date": dt,
            "conf": conf, "source": source}


def parse_text(text: str, source: str, base_conf: float = 0.98) -> list[dict]:
    lines: list[dict] = []
    mapping: Optional[dict[str, int]] = None
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            mapping = None if not line.startswith("|") else mapping
            continue
        cells = _split_row(line)
        if cells is not None:
            if all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) or c == "" for c in cells):
                continue
            header = _map_header(cells)
            if ("qty" in header and ("ref" in header or "desc" in header)) and not _find_sku(line):
                mapping = header
                continue
            if mapping:
                row = _row_to_line(cells, mapping, source, base_conf)
                if row:
                    lines.append(row)
                continue
        row = _free_line(line, source)
        if row:
            lines.append(row)
    return lines


def client_reference(text: str) -> Optional[str]:
    m = CLIENT_REF_RE.search(text or "")
    return m.group(1).rstrip(".,;") if m else None


def unit_family(unit: str) -> Optional[str]:
    u = norm(unit).strip(". ")
    if not u:
        return None
    for fam, words in UNIT_SYNONYMS.items():
        if u in words:
            return fam
    return None


def similarity(a: str, b: str) -> float:
    ta = {t for t in re.findall(r"[a-z0-9]+", norm(a)) if len(t) > 1}
    tb = {t for t in re.findall(r"[a-z0-9]+", norm(b)) if len(t) > 1}
    if not ta or not tb:
        return 1.0
    return len(ta & tb) / max(1, min(len(ta), len(tb)))


class ExtractedLine(BaseModel):
    reference: Optional[str] = None
    description: str = ""
    quantity: Optional[float] = None
    unit: str = ""
    unitPrice: Optional[float] = None
    requestedDate: Optional[str] = None
    confidence: float = Field(default=0.8, ge=0, le=1)


class ExtractionOut(BaseModel):
    lines: list[ExtractedLine] = Field(default_factory=list)
    clientReference: Optional[str] = None


EXTRACT_SYSTEM = (
    "You are the extraction agent of a B2B electrical distributor. Extract the order lines from the message and its "
    "attachments. Return JSON {\"lines\": [{\"reference\": str|null, \"description\": str, \"quantity\": number|null, "
    "\"unit\": str, \"unitPrice\": number|null, \"requestedDate\": \"YYYY-MM-DD\"|null, \"confidence\": 0..1}], "
    "\"clientReference\": str|null}. Do not invent lines; use null when a field is absent."
)


async def extract_llm(body: str, attachments_text: str, correlation_id: str = ""):
    user = "Extract the order lines.\n" + wrap(f"{body[:6000]}\n\n{attachments_text[:8000]}")
    return await foundry.agent_json("extraction", "extract", {"body": body[:6000], "attachments": attachments_text[:8000]},
                                    correlation_id, ExtractionOut, tier="standard", system=EXTRACT_SYSTEM, user=user,
                                    max_tokens=1500)


# ----- step implementation --------------------------------------------------------------------------
ORDER_ID_RE = re.compile(r"(?:commande|order|pedido|cde|cmd|n°|no\.?|#)\s*(?:n°|no\.?|nº|#|num(?:ero|éro)?)?\s*:?\s*(\d{4,6})\b", re.I)
INVOICE_RE = re.compile(r"\b(INV-\d{4}-\d{4,6})\b")
PO_RE = re.compile(r"\b(PO-\d{4,6})\b")
SVC_RE = re.compile(r"\b(SVC-\d{4}-\d{3})\b")


def references(text: str) -> dict:
    return {
        "orderIds": sorted(set(ORDER_ID_RE.findall(text or "")), key=lambda x: (len(x), x)),
        "invoiceIds": sorted(set(INVOICE_RE.findall(text or ""))),
        "poIds": sorted(set(PO_RE.findall(text or ""))),
        "serviceContracts": sorted(set(SVC_RE.findall(text or ""))),
        "dates": [d for d in (parse_date(m.group(0)) for m in DATE_RE.finditer(text or "")) if d],
        "clientReference": client_reference(text or ""),
    }


def merge_answers(raw: list[dict]) -> list[dict]:
    """A later line for the same reference completes an earlier line that lacked its quantity (clarification answer)."""
    out: list[dict] = []
    for r in raw:
        prev = next((o for o in out if r.get("ref") and o.get("ref") == r.get("ref") and not o.get("quantity")), None)
        if prev is not None and r.get("quantity"):
            prev["quantity"] = r["quantity"]
            prev["conf"]["quantity"] = r["conf"].get("quantity") or 0.95
            for k in ("unit", "price", "date"):
                if r.get(k) and not prev.get(k):
                    prev[k] = r[k]
            continue
        out.append(r)
    return out


async def _resolve_line(req, st, raw: dict, line_no: int):
    from .. import capabilities as cap
    from ..models import RequestLine
    from .common import add_finding
    conf = dict(raw["conf"])
    line = RequestLine(line_no=line_no, requested_ref=raw.get("ref"), requested_description=raw.get("description") or "",
                       quantity=raw.get("quantity") or 0, unit=(raw.get("unit") or "").upper() or "PCE",
                       requested_price=raw.get("price"), requested_date=raw.get("date"))
    item = None
    try:
        if raw.get("ref"):
            data = await cap.call(req, st, "product.search", {"reference": raw["ref"]})
            items = data.get("items") or []
            item = next((i for i in items if (i.get("sku") or "").upper() == raw["ref"].upper()), None)
        if item is None and raw.get("ean"):
            data = await cap.call(req, st, "product.search", {"ean": raw["ean"]})
            items = data.get("items") or []
            item = items[0] if items else None
        if item is None and raw.get("description"):
            data = await cap.call(req, st, "product.search", {"query": raw["description"]})
            items = data.get("items") or []
            if items:
                item = items[0]
                conf["ref"] = min(conf.get("ref") or 0.8, 0.8)
    except cap.CapabilityError as exc:
        if exc.transient:
            raise
        item = None
    if item is None:
        line.availability = "unknown"
        line.note = "Item not found in the catalogue"
        conf["ref"] = 0.3
        add_finding(req, "missing_data", "high", "extraction", f"Line {line_no}: item '{raw.get('ref') or raw.get('description')}' "
                    "not found in the catalogue (reference, EAN and description searched)", line_no=line_no,
                    data={"field": "item", "requested": raw.get("ref") or raw.get("description")})
    else:
        line.resolved_sku = item.get("sku")
        line.resolved_description = item.get("description")
        line._fields.update(listPrice=item.get("listPrice"), packSize=item.get("packSize") or 1,
                            salesUnit=item.get("unit") or "PCE", status=item.get("status"), successor=item.get("successorSku"),
                            brand=item.get("brand"), weightKg=item.get("weightKg"))
        sales_unit = (item.get("unit") or "PCE").upper()
        fam = unit_family(raw.get("unit") or "")
        if not raw.get("unit"):
            line.unit = sales_unit
            conf["unit"] = 0.95  # defaulted from the catalogue sales unit
        elif fam == "PACK" and (item.get("packSize") or 1) > 1:
            pack = int(item.get("packSize") or 1)
            line.note = f"Converted {raw.get('quantity'):g} {raw.get('unit')} × {pack} = {(raw.get('quantity') or 0) * pack:g} {sales_unit}"
            line.quantity = (raw.get("quantity") or 0) * pack
            line.unit = sales_unit
        elif fam == "M" and sales_unit == "ROL":
            m = re.search(r"(\d+)\s*m\b", item.get("description") or "")
            length = int(m.group(1)) if m else 100
            rolls = -(-int(raw.get("quantity") or 0) // length)
            add_finding(req, "packaging_unit", "medium", "extraction",
                        f"Line {line_no}: {raw.get('quantity'):g} m requested, sold by {length} m roll; rounded up to {rolls} ROL (BR-03)",
                        line_no=line_no, data={"requested": raw.get("quantity"), "unit": raw.get("unit"), "rounded": rolls})
            line.quantity = rolls
            line.unit = sales_unit
        elif fam is not None and fam != "PACK" and fam != sales_unit and not (fam == "PCE" and sales_unit == "PCE"):
            if not (fam == "ROL" and sales_unit == "ROL"):
                add_finding(req, "packaging_unit", "medium", "extraction",
                            f"Line {line_no}: unit '{raw.get('unit')}' does not match sales unit {sales_unit}",
                            line_no=line_no, data={"requestedUnit": raw.get("unit"), "salesUnit": sales_unit})
            line.unit = sales_unit
        else:
            line.unit = sales_unit
        if raw.get("description") and item.get("description"):
            sim = similarity(raw["description"], item["description"])
            if sim < 0.25 and raw.get("ref"):
                conf["description"] = 0.5
                add_finding(req, "reference_mismatch", "medium", "extraction",
                            f"Line {line_no}: reference {raw['ref']} is '{item['description']}' but the description reads "
                            f"'{raw['description']}'", line_no=line_no,
                            data={"reference": raw["ref"], "catalogueDescription": item["description"],
                                  "requestedDescription": raw["description"], "similarity": round(sim, 2)})
    values = [v for v in conf.values() if v is not None]
    line.confidence = round(min(values) if values else 0.5, 2)
    line._fields["confidence"] = conf
    if not raw.get("quantity"):
        line.confidence = min(line.confidence, 0.4)
    line.changed_by_step = "extraction"
    return line


async def run(req, st) -> dict:
    import asyncio
    msg = req.message
    full_text = msg.body + "\n" + "\n".join(a.text for a in msg.attachments)
    refs = references(f"{msg.subject}\n{full_text}")
    req._ctx["refs"] = refs
    if req.request_type not in ("sales-order", "order-change"):
        found = [f"{k}={v}" for k, v in refs.items() if v and k != "dates"]
        st.confidence = 0.97 if found else 0.7
        st.outcome = "References extracted: " + (", ".join(found) if found else "none")
        if req.request_type == "order-change":
            pass
        return {"refs": refs}
    raw: list[dict] = parse_text(msg.body, "body", 0.97)
    for a in msg.attachments:
        base = 0.98 if a.content_type in ("application/pdf", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") else 0.96
        raw += parse_text(a.text, f"attachment:{a.name}", base)
    method = "deterministic parser"
    raw = merge_answers(raw)
    if not raw:
        llm = await extract_llm(msg.body, "\n".join(a.text for a in msg.attachments), req.correlation_id)
        if llm.ok:
            st.model, st.model_tier = llm.model, "standard"
            st.cost_eur += llm.cost_eur
            method = "LLM extraction (standard tier, JSON schema)"
            for l in llm.data.lines:
                c = min(0.95, l.confidence)
                raw.append({"ref": l.reference, "ean": None, "description": l.description, "quantity": l.quantity,
                            "unit": l.unit, "price": l.unitPrice, "date": parse_date(l.requestedDate or "") if l.requestedDate else None,
                            "conf": {"ref": c if l.reference else 0.0, "description": c, "quantity": c if l.quantity else 0.0,
                                     "unit": c, "price": c if l.unitPrice is not None else None, "date": None},
                            "source": "llm"})
            if llm.data.clientReference and not refs.get("clientReference"):
                refs["clientReference"] = llm.data.clientReference
    else:
        st.model_tier = "rules"
    if req.request_type == "order-change" and not raw:
        st.outcome = "Change request: no line table, references only"
        st.confidence = 0.9
        return {"refs": refs}
    sem = asyncio.Semaphore(8)

    async def resolve(i, r):
        async with sem:
            return await _resolve_line(req, st, r, i)

    lines = await asyncio.gather(*(resolve(i + 1, r) for i, r in enumerate(raw)))
    req.lines = list(lines)
    pages = sum((a.pages or 0) for a in msg.attachments)
    srcs = sorted({r["source"].split(":")[0] for r in raw})
    avg = sum(l.confidence for l in req.lines) / len(req.lines) if req.lines else 0
    st.confidence = round(avg, 2) if req.lines else 0.3
    st.outcome = (f"{len(req.lines)} line(s) extracted from {' + '.join(srcs) or 'message'}"
                  + (f" ({pages} page(s))" if pages else "") + f" — {method}; "
                  f"{sum(1 for l in req.lines if l.resolved_sku)} resolved in catalogue")
    return {"lines": len(req.lines), "refs": refs}
