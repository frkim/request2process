import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app import config
from app.agents import communication, intake
from app.foundry import Foundry, LLMResult
from app.models import Message, Request, Step
from app.store import store


def hosted_foundry(monkeypatch, envelope):
    monkeypatch.setattr(config, "FOUNDRY_PROJECT_ENDPOINT", "https://example.test/api/projects/p")
    monkeypatch.setattr(store.settings, "llm_enabled", True)
    instance = Foundry()
    credential = SimpleNamespace(get_token=AsyncMock(return_value=SimpleNamespace(token="test-token")))
    monkeypatch.setattr(instance, "_get_credential", lambda: credential)
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"output": [{"type": "message", "content": [
            {"type": "output_text", "text": json.dumps(envelope)}]}]})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs))
    return instance, requests


@pytest.mark.parametrize("valid", [True, False])
def test_hosted_json_response_and_invalid_output(monkeypatch, valid):
    monkeypatch.setattr(config, "FOUNDRY_INTAKE_AGENT", "r2p-intake")
    output = {"requestType": "claim", "language": "en", "confidence": 0.9} if valid else {"confidence": 2}
    instance, requests = hosted_foundry(monkeypatch, {"task": "classify", "output": output, "model": "gpt-5-mini",
                                                      "tokensIn": 100, "tokensOut": 20})
    result = asyncio.run(instance.agent_json("intake", "classify", {"subject": "s", "body": "body"}, "corr-123",
                                             intake.ClassificationOut, tier="small", system="unused", user="unused",
                                             max_tokens=150))
    assert result.ok is valid
    assert requests[0].url.path.endswith("/agents/r2p-intake/endpoint/protocols/openai/responses")
    assert requests[0].headers["X-Correlation-Id"] == "corr-123"
    payload = json.loads(requests[0].content)
    assert payload["store"] is False
    assert json.loads(payload["input"]) == {"task": "classify", "correlationId": "corr-123",
                                            "input": {"subject": "s", "body": "body"}}
    if valid:
        assert result.data.requestType == "claim"
        assert result.tokens_in == 100 and result.tokens_out == 20
    else:
        assert result.error == "hosted-agent: ValidationError"


@pytest.mark.parametrize("envelope_task,output,ok", [("polish", "Bonjour", True), ("justify", "Bonjour", False),
                                                     ("polish", {"text": "Bonjour"}, False)])
def test_hosted_text_agent_validates_task_and_output(monkeypatch, envelope_task, output, ok):
    monkeypatch.setattr(config, "FOUNDRY_COMMUNICATION_AGENT", "r2p-communication")
    monkeypatch.setattr(config, "FOUNDRY_OPENAI_ENDPOINT", "")
    instance, requests = hosted_foundry(monkeypatch, {"task": envelope_task, "output": output, "model": "gpt-5-mini",
                                                      "tokensIn": 1, "tokensOut": 1})
    assert instance.agent_available("communication") and not instance.agent_available("orchestrator")
    result = asyncio.run(instance.agent_text("communication", "polish", {"body": "x"}, "bad id!", tier="small",
                                             system="unused", user="unused", max_tokens=700))
    assert result.ok is ok
    assert requests[0].url.path.endswith("/agents/r2p-communication/endpoint/protocols/openai/responses")
    assert requests[0].headers["X-Correlation-Id"].startswith("corr-")
    if ok:
        assert result.text == "Bonjour" and result.extra["hostedAgent"] == "r2p-communication"


def test_polish_routes_to_hosted_communication_agent(monkeypatch):
    monkeypatch.setattr(config, "FOUNDRY_COMMUNICATION_AGENT", "r2p-communication")
    monkeypatch.setattr(store.settings, "llm_enabled", True)
    hosted = AsyncMock(return_value=LLMResult(ok=True, text="Hello, 10 reels on 2026-12-20.", model="gpt-5-mini"))
    monkeypatch.setattr(communication.foundry, "hosted", hosted)
    req = Request(request_id="r", message=Message(from_="a@example.test", subject="Order", body="Please deliver"),
                  correlation_id="corr-1", language="en")
    step = Step(step_id="s", name="reply", label="Reply", agent_id="communication")
    body = asyncio.run(communication.polish(req, step, "Hi, 10 reels on 2026-12-20."))
    assert body == "Hello, 10 reels on 2026-12-20."
    role, task, payload, correlation_id = hosted.await_args.args[:4]
    assert (role, task, correlation_id) == ("communication", "polish", "corr-1")
    assert payload["language"] == "en" and payload["body"] == "Hi, 10 reels on 2026-12-20."


def test_hosted_failure_keeps_rule_classification(monkeypatch):
    monkeypatch.setattr(config, "FOUNDRY_INTAKE_AGENT", "r2p-intake")
    hosted = AsyncMock(return_value=LLMResult(ok=False, error="hosted-agent"))
    monkeypatch.setattr(intake.foundry, "hosted", hosted)
    req = Request(request_id="r", message=Message(from_="a@example.test", subject="Order", body="Please deliver"),
                  correlation_id="corr-1")
    step = Step(step_id="s", name="classification", label="Classification", agent_id="intake-triage")
    result = asyncio.run(intake.run_classification(req, step))
    assert result["requestType"] == "sales-order"
    assert result["source"] == "keyword rules"
    assert step.model_tier == "rules"
    assert len(step.tool_calls) == 1 and not step.tool_calls[0].ok
    assert hosted.await_args.args[:4] == ("intake", "classify", {"subject": "Order", "body": "Please deliver"}, "corr-1")


@pytest.mark.parametrize("scenario_id,expected", [(None, "claim"), ("S1", "sales-order")])
def test_hosted_classification_respects_fixture_rules(monkeypatch, scenario_id, expected):
    monkeypatch.setattr(config, "FOUNDRY_INTAKE_AGENT", "r2p-intake")
    response = intake.ClassificationOut(requestType="claim", language="en", confidence=0.95)
    hosted = AsyncMock(return_value=LLMResult(ok=True, data=response, model="gpt-5-mini"))
    monkeypatch.setattr(intake.foundry, "hosted", hosted)
    req = Request(request_id="r", message=Message(from_="a@example.test", subject="Order", body="Please deliver"),
                  correlation_id="corr-1", scenario_id=scenario_id)
    step = Step(step_id="s", name="classification", label="Classification", agent_id="intake-triage")
    result = asyncio.run(intake.run_classification(req, step))
    assert result["requestType"] == expected
    assert step.tool_calls[0].ok


def test_hosted_agent_circuit_opens_per_role(monkeypatch):
    monkeypatch.setattr(config, "FOUNDRY_PROJECT_ENDPOINT", "https://example.test/api/projects/p")
    monkeypatch.setattr(config, "FOUNDRY_ASSISTANT_AGENT", "r2p-assistant")
    monkeypatch.setattr(config, "FOUNDRY_COMMUNICATION_AGENT", "r2p-communication")
    monkeypatch.setattr(store.settings, "llm_enabled", True)
    instance = Foundry()
    credential = SimpleNamespace(get_token=AsyncMock(return_value=SimpleNamespace(token="test-token")))
    monkeypatch.setattr(instance, "_get_credential", lambda: credential)
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(503)

    real_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs))
    for _ in range(4):
        result = asyncio.run(instance.hosted("assistant", "ask", {}, "corr-1", "standard"))
    assert result.error == "circuit-open" and len(calls) == 3
    assert not instance.agent_available("assistant") and instance.agent_available("communication")
