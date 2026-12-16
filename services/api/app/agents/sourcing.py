"""Sourcing & reallocation agent: transfer, split delivery and substitution scenarios (FR-11, FR-41, BR-08, BR-13)."""
from __future__ import annotations

from datetime import date

from .. import capabilities as cap
from ..models import ProposalOption
from ..policy import PARTNER_TERMS
from ..util import add_business_days, fmt_qty, utcnow
from .common import estimate_parcels, estimate_weight

KNOWN_POSTAL = {"C-10078": "69800", "C-10021": "69003", "C-10045": "38100", "C-10112": "93000", "C-10150": "69007",
                "C-20003": "46014", "C-30007": "EC2A 4NE"}


def business_days_until(iso_date: str | None) -> int:
    if not iso_date:
        return 0
    try:
        target = date.fromisoformat(iso_date[:10])
    except ValueError:
        return 0
    d = utcnow().date()
    n = 0
    while d < target:
        d = add_business_days(d, 1)
        n += 1
    return n


async def run(req, st) -> dict:
    shortfalls = req._ctx.get("shortfalls") or []
    if not shortfalls:
        st.outcome = "No shortfall: sourcing not needed"
        return {"options": []}
    contract = req._ctx.get("contract") or {}
    party = req._ctx.get("party") or {}
    site = contract.get("preferredSite") or shortfalls[0]["site"] or "LYS"
    split_allowed = bool(contract.get("acceptsPartialDelivery"))
    postal = party.get("postalCode") or KNOWN_POSTAL.get(req.requester.party_id or "", "69000")
    today = utcnow().date().isoformat()
    weight = estimate_weight(req)
    parcels = estimate_parcels(req)
    main = max(shortfalls, key=lambda s: s["shortfall"])
    sku, short, requested = main["sku"], float(main["shortfall"]), float(main["requested"])
    line = next(l for l in req.lines if l.line_no == main["lineNo"])
    avail_pref = float(main.get("availableAtPreferred") or 0)

    # 1. inter-site transfer options (WMS)
    so = await cap.call(req, st, "sourcing.options", {"sku": sku, "quantity": short, "targetSite": site})
    options = [o for o in so.get("options") or [] if (o.get("available") or 0) > 0 and o.get("fromSite") != site]
    options.sort(key=lambda o: (-(min(o["available"], short)), o.get("leadTimeDays") or 9, o.get("transferCost") or 0))
    transfer = options[0] if options else None
    transfer_qty = min(short, float(transfer["available"])) if transfer else 0.0
    transfer_ready = add_business_days(utcnow().date(), int(transfer.get("leadTimeDays") or 1)).isoformat() if transfer else today
    remainder = short - transfer_qty

    # 2. supplier quote for the remainder (A2A, MCP fallback)
    quote = None
    if remainder > 0:
        args = {"sku": sku, "quantity": int(remainder), "deliverTo": site}
        list_price = line._fields.get("listPrice") or 0
        quote, exch = await cap.partner(req, st, "supplier", "quote", args)
        within = (not list_price or quote.get("unitPrice", 0) <= list_price * PARTNER_TERMS["maxSupplierUnitPriceVsList"]) \
            and (quote.get("leadTimeDays") or 0) <= PARTNER_TERMS["maxLeadTimeDays"]
        exch.within_policy = bool(within)
        exch.accepted_terms = (f"{fmt_qty(quote.get('quantity', remainder), 'en')} × {sku} at {quote.get('unitPrice')} EUR, "
                               f"delivered {site} on {quote.get('deliveryDate')} (quote {quote.get('quoteId')}, valid until "
                               f"{quote.get('validUntil')})")
    supplier_ready = (quote or {}).get("deliveryDate") or transfer_ready

    # 3. carrier options for transfer + supplier (single and split)
    ready = sorted({transfer_ready, supplier_ready})
    carrier_args = {"fromSite": site, "toPostalCode": postal, "weightKg": weight, "parcels": parcels,
                    "splitAllowed": split_allowed, "readyDates": ready}
    copts, cex = await cap.partner(req, st, "carrier", "delivery_options", carrier_args)
    single = next((o for o in copts.get("options") or [] if o.get("mode") == "single"), None)
    split = next((o for o in copts.get("options") or [] if o.get("mode") == "split"), None)
    for o in (single, split):
        if o and o.get("totalCost", 0) > PARTNER_TERMS["maxCarrierCostEur"]:
            cex.within_policy = False
    cex.accepted_terms = "; ".join(f"{o['mode']} {o.get('optionId')} {o.get('totalCost')} EUR → {o.get('deliveryDate')}"
                                   for o in (copts.get("options") or []))

    # 4. substitution from the preferred site
    subs = (req._ctx.get("substitutes") or {}).get(sku) or []
    sub_stock = req._ctx.get("substituteStock") or {}
    substitute = None
    for s in subs:
        stock = sub_stock.get(s["sku"]) or {}
        if float(stock.get("shortfall") or 0) <= 0 and stock:
            substitute = (s, stock)
            break
    sub_carrier = None
    if substitute:
        sargs = {"fromSite": site, "toPostalCode": postal, "weightKg": weight, "parcels": parcels,
                 "splitAllowed": False, "readyDates": [today]}
        sc, _ = await cap.partner(req, st, "carrier", "delivery_options", sargs)
        sub_carrier = next((o for o in sc.get("options") or [] if o.get("mode") == "single"), None)

    built: list[ProposalOption] = []
    tcost = float(transfer.get("transferCost") or 0) if transfer else 0.0
    tsrc = transfer.get("fromSite") if transfer else None
    transfers = [{"sku": sku, "quantity": int(transfer_qty), "fromSite": tsrc, "toSite": site}] if transfer_qty > 0 else []
    impact_transfer = (f"{tsrc} free stock of {sku}: {fmt_qty(transfer.get('available'), 'en')} → "
                       f"{fmt_qty(float(transfer.get('available')) - transfer_qty, 'en')} (free stock only, no confirmed "
                       f"order affected)") if transfer else "No inter-site transfer"
    supplier_txt = (f"{fmt_qty(remainder, 'en')} × {sku} from Voltis Industrie (quote {quote.get('quoteId')}, "
                    f"{quote.get('unitPrice')} EUR, delivered {site} {supplier_ready})") if quote else None
    if split and split_allowed:
        ships = split.get("shipments") or []
        first = ships[0]["date"] if ships else split.get("deliveryDate")
        details = [f"Shipment 1 on {first}: {len(req.lines) - 1} available line(s) + {fmt_qty(avail_pref + transfer_qty, 'en')} "
                   f"× {sku}" + (f" ({fmt_qty(transfer_qty, 'en')} transferred {tsrc}→{site}, {tcost:.0f} EUR)" if transfer_qty else "")]
        if supplier_txt:
            details.append(f"Shipment 2 on {split.get('deliveryDate')}: {supplier_txt}")
        details.append(f"Carrier TransAlp split option {split.get('optionId')}: {split.get('totalCost')} EUR")
        opt = ProposalOption(option_id="opt-split", label="Split delivery: transfer + supplier remainder (2 shipments)",
                             kind="split-delivery", cost_eur=round(tcost + float(split.get("totalCost") or 0), 2),
                             lead_time_days=business_days_until(first), delivery_date=first, impact=impact_transfer,
                             score=0.88, details=details)
        opt._plan = {"deliveryMode": "split", "transfers": transfers, "quote": quote, "carrierOption": split,
                     "shortSku": sku, "lineNo": main["lineNo"], "split": {"now": avail_pref + transfer_qty, "later": remainder,
                                                                          "firstDate": first, "laterDate": split.get("deliveryDate")}}
        built.append(opt)
    if single:
        details = []
        if transfer_qty:
            details.append(f"Transfer {fmt_qty(transfer_qty, 'en')} × {sku} {tsrc}→{site} ({tcost:.0f} EUR, ready {transfer_ready})")
        if supplier_txt:
            details.append(supplier_txt)
        details.append(f"Single shipment on {single.get('deliveryDate')} — carrier option {single.get('optionId')}: "
                       f"{single.get('totalCost')} EUR")
        opt = ProposalOption(option_id="opt-single", label="Single delivery: transfer + supplier, one shipment",
                             kind="transfer", cost_eur=round(tcost + float(single.get("totalCost") or 0), 2),
                             lead_time_days=business_days_until(single.get("deliveryDate")),
                             delivery_date=single.get("deliveryDate"), impact=impact_transfer, score=0.82, details=details)
        opt._plan = {"deliveryMode": "single", "transfers": transfers, "quote": quote, "carrierOption": single,
                     "shortSku": sku, "lineNo": main["lineNo"], "singleDate": single.get("deliveryDate")}
        built.append(opt)
    if substitute:
        s, stock = substitute
        delta = float(s.get("priceDelta") or 0)
        sdate = (sub_carrier or {}).get("deliveryDate") or add_business_days(utcnow().date(), 1).isoformat()
        details = [f"Replace {fmt_qty(requested, 'en')} × {sku} by {s['sku']} ({s.get('description', '')}), "
                   f"compatibility {s.get('compatibility')}", f"Price delta {delta:+.2f} EUR/unit "
                   f"({delta * requested:+.2f} EUR), customer acceptance required (contract: no automatic substitution)"
                   if not contract.get("allowAutoSubstitution") else f"Price delta {delta:+.2f} EUR/unit",
                   f"Single shipment from {site} on {sdate}" + (f" — carrier {sub_carrier.get('totalCost')} EUR" if sub_carrier else "")]
        opt = ProposalOption(option_id="opt-subst", label=f"Substitution with {s['sku']} from {site}", kind="substitution",
                             cost_eur=round(delta * requested + float((sub_carrier or {}).get("totalCost") or 0), 2),
                             lead_time_days=business_days_until(sdate), delivery_date=sdate,
                             impact=f"Uses {fmt_qty(requested, 'en')} of {site} free stock of {s['sku']}; no other order affected",
                             score=0.74, details=details)
        opt._plan = {"deliveryMode": "single", "transfers": [], "substitution": {"from": sku, "to": s["sku"],
                                                                                "description": s.get("description"),
                                                                                "priceDelta": delta, "lineNo": main["lineNo"]},
                     "autoSubstitutionAllowed": bool(contract.get("allowAutoSubstitution")), "carrierOption": sub_carrier}
        built.append(opt)
    req._ctx["sourcingOptions"] = built
    st.confidence = 0.9
    routes = sorted({p.route for p in req.partner_exchanges})
    st.outcome = (f"{len(built)} scenario(s) for {fmt_qty(short, 'en')} × {sku}: transfer {fmt_qty(transfer_qty, 'en')} from "
                  f"{tsrc or '-'}, supplier {fmt_qty(remainder, 'en')}, substitute {substitute[0]['sku'] if substitute else '-'}; "
                  f"partners via {'/'.join(routes).upper() or '-'}")
    return {"options": [o.option_id for o in built]}
