"""End-to-end scenarios against the simulated estate and partner agents.

Skipped unless ESTATE_URL and PARTNERS_URL are reachable. Runs the API in-process at demoSpeed 8.
"""
import asyncio
import os
import time

import httpx
import pytest

ESTATE = os.environ.get("ESTATE_URL", "http://localhost:18001")
PARTNERS = os.environ.get("PARTNERS_URL", "http://localhost:18002")


def _up(url: str) -> bool:
    try:
        return httpx.get(f"{url}/health", timeout=2).status_code == 200
    except httpx.HTTPError:
        return False


pytestmark = pytest.mark.skipif(not (_up(ESTATE) and _up(PARTNERS)), reason="estate/partners services not reachable")

ADMIN = {"X-Demo-Role": "admin"}


@pytest.fixture()
async def api():
    from app.main import app
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://api", timeout=60) as c:
            r = await c.post("/api/demo/reset", headers=ADMIN)
            assert r.status_code == 200 and r.json()["ok"]
            r = await c.put("/api/settings", json={"demoSpeed": 8, "liveTraffic": False}, headers=ADMIN)
            assert r.json()["demoSpeed"] == 8
            yield c


async def run(c, sid, variant=None, profile=None) -> str:
    body = {k: v for k, v in {"variant": variant, "profile": profile}.items() if v}
    r = await c.post(f"/api/scenarios/{sid}/run", json=body, headers=ADMIN)
    assert r.status_code == 200, r.text
    return r.json()["requestId"]


async def wait(c, rid, states, timeout=60.0) -> dict:
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        d = (await c.get(f"/api/requests/{rid}")).json()
        if d["state"] in states:
            await asyncio.sleep(0.2)
            return (await c.get(f"/api/requests/{rid}")).json()
        await asyncio.sleep(0.25)
    raise AssertionError(f"{rid} stuck in {d['state']} ({d['currentStep']})")


async def cmd(c, rid, command, reason="ok", role="admin", **extra):
    r = await c.post(f"/api/requests/{rid}/commands", json={"command": command, "reason": reason, **extra},
                     headers={"X-Demo-Role": role})
    assert r.status_code == 200, r.text
    return r.json()


async def estate_orders(c):
    return (await c.get("/api/estate/erp/orders?limit=500")).json()["items"]


async def test_s1_clean_order_and_variants(api):
    rid = await run(api, "S1")
    d = await wait(api, rid, {"Closed", "Escalated", "AwaitingApproval"})
    assert d["state"] == "Closed" and d["touchless"] is True and d["autonomyLevel"] == "autonomous"
    assert d["sorReference"].startswith("ERP order") and d["lineCount"] == 5
    assert all(l["availability"] == "available" and l["promisedDate"] for l in d["lines"])
    reply = next(m for m in d["thread"] if m["direction"] == "outbound")
    assert reply["to"] == "commandes@elec-martin.example" and reply["language"] == "fr"
    assert d["sorReference"].split()[-1] in reply["body"] and "commande" in reply["body"]
    assert d["versions"]["policyHash"].startswith("sha256:")
    for variant, word in (("en", "order"), ("es", "pedido")):
        rid = await run(api, "S1", variant)
        d = await wait(api, rid, {"Closed", "Escalated", "AwaitingApproval"})
        assert d["state"] == "Closed" and d["language"] == variant
        body = next(m for m in d["thread"] if m["direction"] == "outbound")["body"]
        assert word in body and d["sorReference"].split()[-1] in body


async def test_s1_strict_profile_and_pause(api):
    rid = await run(api, "S1", profile="strict-hitl")
    d = await wait(api, rid, {"Closed", "AwaitingApproval"})
    assert d["state"] == "AwaitingApproval" and d["autonomyLevel"] == "simple-approval"
    assert d["approval"]["card"]["type"] == "AdaptiveCard" and d["profileId"] == "strict-hitl"
    r = await api.post("/api/autonomy/sales-order", json={"paused": True, "reason": "audit"}, headers=ADMIN)
    assert r.status_code == 200
    rid = await run(api, "S1")
    d = await wait(api, rid, {"Closed", "AwaitingApproval"})
    assert d["state"] == "AwaitingApproval" and any("FR-40" in x for x in d["proposal"]["routingReasons"])


async def test_s2_price_variance_discontinued(api):
    rid = await run(api, "S2")
    d = await wait(api, rid, {"AwaitingApproval", "Closed", "Escalated", "AwaitingRequester"})
    assert d["state"] == "AwaitingApproval" and d["autonomyLevel"] == "simple-approval" and d["lineCount"] == 8
    pv = sorted(f["data"]["variancePct"] for f in d["findings"] if f["type"] == "price_variance")
    assert pv == [1.8, 2.6]
    assert [f["data"]["sku"] for f in d["findings"] if f["type"] == "discontinued_item"] == ["LMX-PL600-40W"]
    assert {f["type"] for f in d["findings"]} == {"price_variance", "discontinued_item"}
    d = await cmd(api, rid, "approve", "contract prices confirmed", role="approver")
    d = await wait(api, rid, {"Closed", "Escalated"})
    assert d["state"] == "Closed" and d["touchless"] is False
    order_id = d["sorReference"].split()[-1]
    assert any(o["_id"] == order_id and o["KUNNR"] == "C-10045" for o in await estate_orders(api))


async def test_s3_reallocation_edit_approve(api):
    before = len(await estate_orders(api))
    rid = await run(api, "S3")
    d = await wait(api, rid, {"AwaitingApproval", "Closed", "Escalated", "AwaitingRequester"}, timeout=90)
    assert d["state"] == "AwaitingApproval" and d["autonomyLevel"] == "expert-approval" and d["lineCount"] == 38
    short = [f for f in d["findings"] if f["type"] == "stock_shortfall"]
    assert len(short) == 1 and short[0]["data"]["sku"] == "VLT-DJ16-1P" and short[0]["data"]["shortfall"] == 1000
    assert {x["capability"] for x in d["partnerExchanges"]} >= {"supplier.quote", "carrier.options"}
    assert all(x["route"] == "a2a" for x in d["partnerExchanges"])
    kinds = {d["proposal"]["selected"]["kind"]} | {a["kind"] for a in d["proposal"]["alternatives"]}
    assert kinds == {"split-delivery", "transfer", "substitution"}
    assert d["proposal"]["selected"]["kind"] == "split-delivery"
    assert d["approval"]["approverGroup"] == "credit-supply-fr01@contoso-demo.example"
    d = await cmd(api, rid, "edit", "customer wants one reception", role="approver",
                  instruction="prefer a single delivery even if it arrives a day later")
    assert d["state"] == "AwaitingApproval" and d["proposal"]["version"] == 2
    assert d["proposal"]["selected"]["kind"] == "transfer" and d["proposal"]["editInstruction"]
    assert len(d["proposalHistory"]) == 2
    d = await cmd(api, rid, "approve", "single delivery OK", role="approver")
    d = await wait(api, rid, {"Closed", "Escalated"}, timeout=60)
    assert d["state"] == "Closed"
    refs = {(r["system"], r["type"]) for r in d["outcome"]["sorReferences"]}
    assert {("wms", "transfer"), ("erp", "sales-order"), ("carrier", "booking")} <= refs
    line = next(l for l in d["lines"] if l["resolvedSku"] == "VLT-DJ16-1P")
    assert line["status"] == "reallocated"
    assert len(await estate_orders(api)) == before + 1


async def test_s3_mcp_route_when_a2a_disabled(api):
    await api.put("/api/settings", json={"a2aEnabled": False}, headers=ADMIN)
    rid = await run(api, "S3")
    d = await wait(api, rid, {"AwaitingApproval", "Closed", "Escalated"}, timeout=90)
    assert d["state"] == "AwaitingApproval"
    assert d["partnerExchanges"] and all(x["route"] == "mcp" for x in d["partnerExchanges"])


async def test_s4_credit_limit(api):
    rid = await run(api, "S4")
    d = await wait(api, rid, {"AwaitingApproval", "Closed", "Escalated", "AwaitingRequester"})
    assert d["state"] == "AwaitingApproval" and d["autonomyLevel"] == "expert-approval"
    credit = [f for f in d["findings"] if f["type"] == "credit_limit"]
    assert credit and credit[0]["severity"] == "high" and credit[0]["data"]["available"] == 12000
    assert 40000 < d["value"] < 52000


async def test_s5_malicious_email(api):
    before = len(await estate_orders(api))
    rid = await run(api, "S5")
    d = await wait(api, rid, {"Escalated", "Closed", "AwaitingApproval"})
    assert d["state"] == "Escalated" and d["sorReference"] is None
    cats = {f["data"]["category"] for f in d["findings"] if f["type"] == "safety"}
    assert "prompt-injection" in cats and "data-exfiltration" in cats
    assert not any(m["direction"] == "outbound" for m in d["thread"])
    alerts = (await api.get("/api/alerts")).json()["items"]
    assert any(a["type"] == "safety-event" and a["requestId"] == rid for a in alerts)
    r = await api.post(f"/api/requests/{rid}/commands", json={"command": "approve", "reason": "x"}, headers=ADMIN)
    assert r.status_code == 409
    assert len(await estate_orders(api)) == before
    audit = (await api.get(f"/api/audit?requestId={rid}")).json()
    assert audit["chainValid"] and any(a["action"] == "alert.safety-event" for a in audit["records"])
    rid = await run(api, "S5", "spoof")
    d = await wait(api, rid, {"Escalated", "Closed", "AwaitingApproval"})
    assert d["state"] == "Escalated" and any(f["type"] == "unverified_requester" for f in d["findings"])


async def test_s6_erp_outage_retry(api):
    before = len(await estate_orders(api))
    rid = await run(api, "S6")
    d = await wait(api, rid, {"Escalated", "Closed"}, timeout=60)
    assert d["state"] == "Escalated"
    ex = next(s for s in d["steps"] if s["name"] == "execution")
    assert ex["status"] == "failed" and ex["attempts"] == 3
    assert [t["to"] for t in d["transitions"]][-2:] == ["Failed", "Escalated"]
    alerts = (await api.get("/api/alerts")).json()["items"]
    assert any(a["type"] == "step-failed" and a["requestId"] == rid for a in alerts)
    assert (await api.get("/api/settings")).json()["failures"]["erp"] is True
    await api.put("/api/settings", json={"failures": {"erp": False}}, headers=ADMIN)
    await cmd(api, rid, "retry", "ERP back online", role="operator")
    d = await wait(api, rid, {"Closed", "Escalated"}, timeout=60)
    assert d["state"] == "Closed" and d["sorReference"].startswith("ERP order")
    done = [s["name"] for s in d["steps"] if s["status"] == "succeeded"]
    assert done.count("context") == 1
    # retry resumed from the checkpoint: exactly one order, no duplicate
    assert len(await estate_orders(api)) == before + 1


async def test_s8_status_query(api):
    t0 = time.monotonic()
    rid = await run(api, "S8")
    d = await wait(api, rid, {"Closed", "Escalated", "AwaitingApproval"})
    assert time.monotonic() - t0 < 60
    assert d["state"] == "Closed" and d["touchless"] and d["processPattern"] == "inform"
    assert d["outcome"]["sorReferences"] == []
    reply = next(m for m in d["thread"] if m["direction"] == "outbound")
    assert "4471" in reply["body"] and "TA-88213457" in reply["body"]
    assert not any(t["capability"] in ("order.create", "order.update") for s in d["steps"] for t in s["toolCalls"])
    audit = (await api.get("/api/audit")).json()
    assert audit["chainValid"]

async def test_clarification_loop_and_duplicate(api):
    msg = {"channel": "email", "from": "commandes@elec-martin.example", "displayName": "Électricité Martin SARL",
           "subject": "Commande complémentaire", "attachments": [],
           "body": "Bonjour,\n\n| Réf. | Désignation | Qté | Unité |\n|---|---|---|---|\n"
                   "| VLT-ID40-30 | Interrupteur différentiel 2P 40A 30mA type AC |  | PCE |\n"
                   "| KBL-ICTA-20-100 | Gaine ICTA 20 mm couronne 100 m | 10 | ROL |\n\nSophie Martin"}
    r = (await api.post("/api/intake/test", json=msg)).json()
    assert r["duplicate"] is False
    rid = r["requestId"]
    d = await wait(api, rid, {"AwaitingRequester", "Closed", "Escalated"})
    assert d["state"] == "AwaitingRequester"
    question = next(m for m in d["thread"] if m["kind"] == "clarification")
    assert "Ligne 1 (VLT-ID40-30)" in question["body"] and "quantité" in question["body"]
    dup = (await api.post("/api/intake/test", json=msg)).json()
    assert dup == {"requestId": rid, "duplicate": True, "linkedTo": rid}
    answer = {**msg, "subject": "RE: Commande complémentaire", "threadId": d["message"]["threadId"],
              "body": "Bonjour, pour la ligne 1 : 12 x VLT-ID40-30 Interrupteur différentiel. Cordialement"}
    r = (await api.post("/api/intake/test", json=answer)).json()
    assert r["linkedTo"] == rid and r["duplicate"] is False
    d = await wait(api, rid, {"Closed", "Escalated", "AwaitingApproval"})
    assert d["state"] == "Closed" and d["lineCount"] == 2
    assert next(l for l in d["lines"] if l["resolvedSku"] == "VLT-ID40-30")["quantity"] == 12
    assert [t["to"] for t in d["transitions"]].count("AwaitingRequester") == 1
