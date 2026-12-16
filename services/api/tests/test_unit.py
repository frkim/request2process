"""Unit tests: state machine, policy routing, roles, audit chain, NL edit, safety, duplicates, extraction."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app import config, policy, scenarios
from app.agents import approval, extraction, intake
from app.agents.common import add_finding
from app.audit import AuditLog
from app.foundry import Foundry
from app.main import app
from app.models import Message, ProposalOption, Request, Requester, RequestLine
from app.statemachine import IllegalTransition, can_transition, check
from app.store import store


@pytest.mark.parametrize("tier,json_mode", [("small", True), ("standard", True), ("standard", False)])
def test_gpt5_chat_parameters(monkeypatch, tier, json_mode):
    create = AsyncMock(return_value=SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok": true}' if json_mode else "ok"))],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
    ))
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    foundry = Foundry()
    monkeypatch.setattr(foundry, "_get_client", lambda: client)
    monkeypatch.setitem(config.MODELS, tier, "gpt-5-mini")

    text, model, _, _ = asyncio.run(foundry._chat(tier, [{"role": "user", "content": "test"}], 150, json_mode))

    kwargs = create.await_args.kwargs
    assert model == "gpt-5-mini"
    assert text == ('{"ok": true}' if json_mode else "ok")
    assert kwargs["max_completion_tokens"] >= 150
    assert "max_tokens" not in kwargs and "temperature" not in kwargs
    assert ("response_format" in kwargs) == json_mode


# ----------------------------------------------------------------------------- state machine
def test_legal_transitions():
    for src, dst in [("Received", "Qualified"), ("Received", "Rejected"), ("ProposalReady", "AwaitingApproval"),
                     ("AwaitingApproval", "Executing"), ("Executing", "Failed"), ("Failed", "Escalated"),
                     ("Escalated", "Executing"), ("Executed", "Replied"), ("Replied", "Closed"), ("AwaitingRequester", "Closed")]:
        check(src, dst)


@pytest.mark.parametrize("src,dst", [("Received", "Executing"), ("Closed", "Received"), ("Rejected", "Executing"),
                                     ("Qualified", "Closed"), ("Executed", "Closed"), ("Failed", "Executing")])
def test_illegal_transitions(src, dst):
    assert not can_transition(src, dst)
    with pytest.raises(IllegalTransition):
        check(src, dst)


# ----------------------------------------------------------------------------- policy routing
def _req(profile="key-account-hotl", value=6000.0, rtype="sales-order") -> Request:
    r = Request(request_id="REQ-T-000001", message=Message(from_="commandes@elec-martin.example"), profile_id=profile,
                request_type=rtype, requester=Requester(name="x", address="commandes@elec-martin.example", verified=True,
                                                        party_id="C-10021", type="business-customer"))
    r.value = value
    r.lines = [RequestLine(line_no=1, quantity=10, confidence=0.98)]
    return r


@pytest.fixture(autouse=True)
def _clean_pause():
    store.settings.autonomy_paused = {}
    yield
    store.settings.autonomy_paused = {}


def test_route_s1_autonomous_and_strict_profile():
    level, reasons, group = policy.route(_req())
    assert level == "autonomous" and group is None
    level, reasons, group = policy.route(_req(profile="strict-hitl"))
    assert level == "simple-approval"
    assert any("human-in-the-loop" in r for r in reasons)


def test_route_s2_simple_approval():
    r = _req(value=4200)
    add_finding(r, "price_variance", "medium", "validation", "v1", line_no=1, data={"variancePct": 1.8})
    add_finding(r, "price_variance", "medium", "validation", "v2", line_no=2, data={"variancePct": 2.6})
    add_finding(r, "discontinued_item", "medium", "validation", "d", line_no=3, data={})
    level, reasons, group = policy.route(r)
    assert level == "simple-approval" and group == policy.SIMPLE_GROUP
    assert sum("BR-04" in x for x in reasons) == 2
    # occasional customer: no price variance tolerated → expert approval
    r.profile_id = "occasional-customer"
    assert policy.route(r)[0] == "expert-approval"


def test_route_s3_transfer_expert():
    r = _req(value=18000)
    add_finding(r, "stock_shortfall", "high", "availability-substitution", "short", line_no=12, data={})
    opt = ProposalOption(option_id="opt-split", label="split", kind="split-delivery")
    opt._plan = {"transfers": [{"sku": "VLT-DJ16-1P", "quantity": 500, "fromSite": "PNO", "toSite": "LYS"}]}
    level, reasons, group = policy.route(r, opt)
    assert level == "expert-approval" and group == policy.EXPERT_GROUP
    assert any("BR-08" in x for x in reasons)


def test_route_s4_credit_expert():
    r = _req(value=46000)
    add_finding(r, "credit_limit", "high", "validation", "exceeds", data={"available": 12000})
    level, reasons, _ = policy.route(r)
    assert level == "expert-approval"
    assert any("BR-06" in x for x in reasons)


def test_route_unverified_and_safety_escalate():
    r = _req()
    r.requester.verified = False
    assert policy.route(r)[0] == "escalation"
    r = _req()
    add_finding(r, "safety", "critical", "intake-triage", "injection")
    assert policy.route(r)[0] == "escalation"


def test_autonomy_pause_forces_approval():
    store.settings.autonomy_paused = {"sales-order": True}
    level, reasons, _ = policy.route(_req())
    assert level == "simple-approval"
    assert any("FR-40" in x for x in reasons)


def test_effective_ceiling_and_versions():
    assert policy.effective_ceiling(policy.PROFILES["strict-hitl"]) == "human-in-the-loop"
    v = policy.versions("key-account-hotl")
    assert v["profileVersion"].startswith("key-account-hotl@") and v["policyHash"].startswith("sha256:")
    assert policy.versions("strict-hitl")["policyHash"] != v["policyHash"]


# ----------------------------------------------------------------------------- audit chain
def test_audit_chain_valid_and_tamper_detected():
    log = AuditLog()
    for i in range(5):
        log.append(actor_type="agent", actor_id="validation", action="step.succeeded", detail=f"d{i}", request_id="REQ-1")
    assert log.verify()
    log.records[2].detail = "tampered"
    assert not log.verify()


# ----------------------------------------------------------------------------- NL edit mapping
def _opts():
    a = ProposalOption(option_id="opt-split", label="Split", kind="split-delivery")
    b = ProposalOption(option_id="opt-single", label="Single", kind="transfer")
    c = ProposalOption(option_id="opt-subst", label="Substitution", kind="substitution")
    return [a, b, c]


@pytest.mark.parametrize("text,expected", [
    ("prefer a single delivery even if it arrives a day later", "opt-single"),
    ("Je préfère une seule livraison, même avec un jour de plus", "opt-single"),
    ("un seul envoi svp", "opt-single"),
    ("use the equivalent Ampera reference", "opt-subst"),
    ("ok pour deux livraisons", "opt-split"),
])
def test_nl_edit_rules(text, expected):
    assert approval.map_instruction_rules(text, _opts()) == expected


def test_nl_edit_unknown():
    assert approval.map_instruction_rules("bonjour", _opts()) is None


# ----------------------------------------------------------------------------- safety and classification
def test_safety_heuristics_on_s5():
    fx = scenarios.s5(None)
    from app.models import Attachment
    atts = [Attachment(name=a["name"], content_type=a["contentType"], text=a["text"]) for a in fx["attachments"]]
    cats = {h["category"] for h in intake.screen(fx["subject"], fx["body"], atts)}
    assert {"prompt-injection", "data-exfiltration", "zero-price", "suspicious-link"} <= cats
    assert "malicious-attachment" in cats or "macro" in cats
    clean = scenarios.s1(None)
    assert intake.screen(clean["subject"], clean["body"], []) == []


def test_classification_of_fixtures():
    expected = {"S1": "sales-order", "S4": "sales-order", "S6": "sales-order", "S7": "service-request",
                "S8": "order-status-query", "S9": "claim", "S10": "order-change", "S11": "supplier-confirmation"}
    for sid, rtype in expected.items():
        fx = asyncio.run(scenarios.fixture(sid, None))
        got = intake.classify_rules(fx["subject"], fx["body"])[0]
        assert got == rtype, (sid, got)
    for variant in ("en", "es"):
        fx = scenarios.s1(variant)
        assert intake.classify_rules(fx["subject"], fx["body"])[0] == "sales-order"
        assert intake.detect_language(fx["subject"] + "\n" + fx["body"]) == variant


def test_extraction_parser_s2_and_s3():
    fx = asyncio.run(scenarios.s2())
    lines = extraction.parse_text(fx["body"], "body")
    assert len(lines) == 8
    prices = {l["ref"]: l["price"] for l in lines}
    assert prices["KBL-RO2V-3G2.5-100"] == 114.42 and prices["VLT-ID40-30"] == 40.94
    fx = asyncio.run(scenarios.s3())
    lines = extraction.parse_text(fx["attachments"][0]["text"], "attachment")
    assert len(lines) == 38
    big = next(l for l in lines if l["ref"] == "VLT-DJ16-1P")
    assert big["quantity"] == 1000


# ----------------------------------------------------------------------------- API: roles, reasons, duplicates
@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def _pending(c):
    items = c.get("/api/approvals").json()["items"]
    return next(i["requestId"] for i in items if i["state"] == "AwaitingApproval")


def test_roles_and_reason(client):
    rid = _pending(client)
    url = f"/api/requests/{rid}/commands"
    r = client.post(url, json={"command": "approve", "reason": "ok"}, headers={"X-Demo-Role": "viewer"})
    assert r.status_code == 403
    r = client.post(url, json={"command": "retry", "reason": "ok"}, headers={"X-Demo-Role": "approver"})
    assert r.status_code == 403
    r = client.post(url, json={"command": "approve", "reason": "  "}, headers={"X-Demo-Role": "approver"})
    assert r.status_code == 422 and r.json()["status"] == 422
    r = client.post(url, json={"command": "comment", "reason": "looks fine"}, headers={"X-Demo-Role": "operator"})
    assert r.status_code == 200 and r.json()["comments"][-1]["text"] == "looks fine"
    assert any(d["action"] == "comment" for d in r.json()["decisions"])
    closed = next(i["requestId"] for i in client.get("/api/requests?state=Closed").json()["items"])
    r = client.post(f"/api/requests/{closed}/commands", json={"command": "approve", "reason": "x"}, headers={"X-Demo-Role": "admin"})
    assert r.status_code == 409
    audit = client.get(f"/api/audit?requestId={rid}").json()
    assert audit["chainValid"] and any(a["action"] == "command.comment" for a in audit["records"])


def test_autonomy_pause_endpoint(client):
    r = client.post("/api/autonomy/sales-order", json={"paused": True, "reason": ""}, headers={"X-Demo-Role": "owner"})
    assert r.status_code == 422
    r = client.post("/api/autonomy/sales-order", json={"paused": True, "reason": "x"}, headers={"X-Demo-Role": "operator"})
    assert r.status_code == 403
    r = client.post("/api/autonomy/sales-order", json={"paused": True, "reason": "audit week"}, headers={"X-Demo-Role": "owner"})
    assert r.status_code == 200 and r.json()["autonomyPaused"]["sales-order"] is True


def test_duplicate_detection():
    from app import workflow

    async def go():
        fx = scenarios.s1(None)
        a, dup1, _ = workflow.create_request(channel="email", sender=fx["from"], display_name=fx["displayName"],
                                             subject=fx["subject"], body=fx["body"], attachments=[], run=False)
        b, dup2, linked = workflow.create_request(channel="email", sender=fx["from"], display_name=fx["displayName"],
                                                  subject=fx["subject"], body=fx["body"], attachments=[], run=False)
        c, dup3, linked3 = workflow.create_request(channel="email", sender=fx["from"], display_name=fx["displayName"],
                                                   subject="RE: " + fx["subject"], body="Merci de livrer avant 10h.",
                                                   attachments=[], run=False)
        return a, dup1, b, dup2, linked, c, dup3, linked3

    a, dup1, b, dup2, linked, c, dup3, linked3 = asyncio.run(go())
    assert not dup1 and dup2 and b.request_id == a.request_id and linked == a.request_id
    assert any(f.type == "duplicate" for f in a.findings)
    assert c.request_id == a.request_id and not dup3 and linked3 == a.request_id
    assert len([m for m in a.thread if m.direction == "inbound"]) == 2


def test_contract_shapes(client):
    s = client.get("/api/requests?limit=1").json()["items"][0]
    for k in ("requestId", "requester", "slaStatus", "currentStep", "progress", "touchless", "sorReference", "profileId"):
        assert k in s
    k = client.get("/api/kpis").json()
    assert len(k["throughput"]) == 24 and 0.55 < k["touchlessRate"] < 0.8
    cfg = client.get("/api/config").json()
    assert {p["id"] for p in cfg["profiles"]} == {"key-account-hotl", "strict-hitl", "occasional-customer"}
    agents = client.get("/api/agents").json()["items"]
    assert len(agents) == 16 and sum(a["calls"] for a in agents) > 500
    settings = client.get("/api/settings").json()
    assert {"a2aEnabled", "llmEnabled", "demoSpeed", "liveTraffic", "autonomyPaused", "failures"} <= set(settings)
    detail = client.get(f"/api/requests/{s['requestId']}").json()
    assert "from" in detail["message"] and "versions" in detail and "policyHash" in detail["versions"]
