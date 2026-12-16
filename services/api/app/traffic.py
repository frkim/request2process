"""Live traffic generator: realistic background requests from catalogue items and non-key customers."""
from __future__ import annotations

import asyncio
import logging
import random
import time

from . import capabilities as cap
from . import config
from .estate_link import health
from .store import store
from .util import business_day, fmt_date

log = logging.getLogger("r2p.traffic")
_cache: dict = {"skus": [], "accounts": [], "at": 0.0}
FALLBACK_ACCOUNTS = [
    {"partyId": "C-30007", "name": "Northbridge Facilities Ltd", "email": "orders@northbridge-fm.example", "country": "GB",
     "contactName": "Oliver Grant"},
    {"partyId": "C-20003", "name": "Instalaciones Levante S.L.", "email": "pedidos@inst-levante.example", "country": "ES",
     "contactName": "Marta Ferrer"},
]
_rng = random.Random()


async def refresh(force: bool = False) -> None:
    if not force and time.monotonic() - _cache["at"] < 600 and _cache["skus"]:
        return
    try:
        data = await cap.get_json(f"{config.ESTATE_URL}/catalog/skus", timeout=4.0)
        items = data.get("items") if isinstance(data, dict) else data
        _cache["skus"] = [i for i in items or [] if i.get("status", "active") == "active" and i.get("sku")]
        acc = await cap.get_json(f"{config.ESTATE_URL}/systems/crm/accounts?limit=200", timeout=4.0)
        accounts = [a for a in (acc.get("items") or []) if a.get("email") and a.get("tier") != "key-account"]
        _cache["accounts"] = accounts or FALLBACK_ACCOUNTS
        _cache["at"] = time.monotonic()
    except Exception as exc:  # noqa: BLE001
        log.debug("traffic refresh failed: %s", exc)
        _cache["accounts"] = _cache["accounts"] or FALLBACK_ACCOUNTS


def _lang(acct: dict) -> str:
    c = (acct.get("country") or "FR").upper()
    return "es" if c == "ES" else "en" if c in ("GB", "IE", "US") else "fr"


async def generate_one() -> str | None:
    from . import workflow
    await refresh()
    if not _cache["accounts"]:
        return None
    acct = _rng.choice(_cache["accounts"])
    lang = _lang(acct)
    contact = acct.get("contactName") or ""
    kind = _rng.choices(["status", "order", "variance", "offtopic"], [45, 40, 10, 5])[0]
    channel = _rng.choice(["email"] * 6 + ["portal", "teams"])
    profile = "occasional-customer" if acct.get("tier") == "occasional" else store.settings.active_profile
    if kind == "offtopic":
        subject = _rng.choice(["Invitation : salon Elec Expo 2027", "Newsletter fournisseurs — décembre", "Offre exceptionnelle SEO"])
        body = "Bonjour,\n\nDécouvrez notre newsletter et nos offres exclusives. Pour vous désabonner, répondez STOP.\n"
        sender, display = _rng.choice(["news@elec-expo.example", "contact@seo-booster.example"]), "Marketing"
    elif kind == "status":
        try:
            data = await cap.call(None, None, "order.search", {"partyId": acct["partyId"]})
            orders = [o for o in data.get("orders") or [] if o.get("status") not in ("cancelled",)]
        except Exception:  # noqa: BLE001
            orders = []
        if not orders:
            return None
        orders.sort(key=lambda o: o.get("date") or "", reverse=True)
        oid = _rng.choice(orders[:4])["orderId"]
        subject = {"fr": _rng.choice([f"Où en est ma commande {oid} ?", f"Suivi de la commande {oid}"]),
                   "en": f"Where is my order {oid}?", "es": f"¿Dónde está mi pedido {oid}?"}[lang]
        body = {"fr": f"Bonjour,\n\nPouvez-vous me dire où en est la commande {oid} ?\n\nMerci,\n{contact}",
                "en": f"Hello,\n\nCould you tell me the status of order {oid}?\n\nThanks,\n{contact}",
                "es": f"Hola:\n\n¿Podrían indicarme el estado del pedido {oid}?\n\nGracias,\n{contact}"}[lang]
        sender, display = acct["email"], acct.get("name", "")
    else:
        skus = [s for s in _cache["skus"] if (s.get("listPrice") or 0) < 120] or _cache["skus"]
        if not skus:
            return None
        picks = _rng.sample(skus, min(len(skus), _rng.randint(1, 4)))
        d = fmt_date(business_day(_rng.choice([2, 3, 5])), lang)
        rows = []
        for i, s in enumerate(picks):
            pack = int(s.get("packSize") or 1)
            q = pack * _rng.randint(1, 4) if pack > 1 else _rng.randint(2, 15)
            price = ""
            if kind == "variance" and i == 0:
                try:
                    pr = await cap.call(None, None, "price.get", {"partyId": acct["partyId"], "skus": [s["sku"]]})
                    cp = (pr.get("prices") or [{}])[0].get("contractPrice")
                    if cp:
                        price = f"{cp * _rng.choice([1.008, 1.012, 1.021]):.2f}".replace(".", "," if lang != "en" else ".") + " €"
                except Exception:  # noqa: BLE001
                    pass
            rows.append([s["sku"], s.get("description", ""), str(q), s.get("unit", "PCE"), price or "—", d])
        hdr = {"fr": ["Réf.", "Désignation", "Qté", "Unité", "Prix unit. HT", "Date souhaitée"],
               "en": ["Item", "Description", "Qty", "Unit", "Unit price", "Requested date"],
               "es": ["Referencia", "Descripción", "Cantidad", "Unidad", "Precio", "Fecha deseada"]}[lang]
        table = "\n".join(["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)] + ["| " + " | ".join(r) + " |" for r in rows])
        ref = f"{acct['name'].split()[0][:3].upper()}-{_rng.randint(1000, 9999)}"
        subject = {"fr": f"Commande {ref}", "en": f"Purchase order {ref}", "es": f"Pedido {ref}"}[lang]
        body = {"fr": f"Bonjour,\n\nMerci d'enregistrer la commande suivante :\n\n{table}\n\nNotre référence : {ref}.\n\nCordialement,\n{contact}",
                "en": f"Hello,\n\nPlease supply the following:\n\n{table}\n\nOur reference: {ref}.\n\nKind regards,\n{contact}",
                "es": f"Buenos días:\n\nLes rogamos nos envíen:\n\n{table}\n\nNuestra referencia: {ref}.\n\nUn saludo,\n{contact}"}[lang]
        sender, display = acct["email"], acct.get("name", "")
    req, _, _ = workflow.create_request(channel=channel, sender=sender, display_name=display, subject=subject, body=body,
                                        attachments=[], profile_id=profile)
    return req.request_id


async def loop() -> None:
    await asyncio.sleep(8)
    while True:
        interval = max(5.0, store.settings.live_traffic_interval_sec) / max(0.1, store.settings.demo_speed)
        await asyncio.sleep(interval * _rng.uniform(0.7, 1.3))
        if not store.settings.live_traffic or health.get("estate") != "up":
            continue
        try:
            await generate_one()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception("live traffic generation failed")
