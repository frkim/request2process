import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app import config
from app.agents import intake
from app.foundry import Foundry, LLMResult
from app.models import Message, Request, Step
from app.store import store


@pytest.mark.parametrize("valid", [True, False])
def test_hosted_response_and_invalid_output(monkeypatch, valid):
    monkeypatch.setattr(config, "FOUNDRY_PROJECT_ENDPOINT", "https://example.test/api/projects/p")
    monkeypatch.setattr(config, "FOUNDRY_INTAKE_AGENT", "r2p-intake")
    monkeypatch.setattr(store.settings, "llm_enabled", True)
    instance = Foundry()
    credential = SimpleNamespace(get_token=AsyncMock(return_value=SimpleNamespace(token="test-token")))
    monkeypatch.setattr(instance, "_get_credential", lambda: credential)
    requests = []

    def handle(request):
        requests.append(request)
        classification = {"requestType": "claim", "language": "en", "confidence": 0.9} if valid else {"confidence": 2}
        envelope = {"classification": classification, "model": "gpt-5-mini", "tokensIn": 100, "tokensOut": 20}
        return httpx.Response(200, json={"output": [{"type": "message", "content": [
            {"type": "output_text", "text": json.dumps(envelope)}]}]})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs))
    result = asyncio.run(instance.hosted_classification("subject", "body", "corr-123", intake.ClassificationOut))
    assert result.ok is valid
    assert requests[0].url.path.endswith("/agents/r2p-intake/endpoint/protocols/openai/responses")
    assert requests[0].headers["X-Correlation-Id"] == "corr-123"
    payload = json.loads(requests[0].content)
    assert payload["store"] is False
    assert json.loads(payload["input"])["body"] == "body"
    if valid:
        assert result.data.requestType == "claim"
        assert result.tokens_in == 100 and result.tokens_out == 20
    else:
        assert result.error == "hosted-agent: ValidationError"


def test_hosted_failure_keeps_rule_classification(monkeypatch):
    monkeypatch.setattr(config, "FOUNDRY_INTAKE_AGENT", "r2p-intake")
    hosted = AsyncMock(return_value=LLMResult(ok=False, error="hosted-agent"))
    monkeypatch.setattr(intake.foundry, "hosted_classification", hosted)
    req = Request(request_id="r", message=Message(from_="a@example.test", subject="Order", body="Please deliver"),
                  correlation_id="corr-1")
    step = Step(step_id="s", name="classification", label="Classification", agent_id="intake-triage")
    result = asyncio.run(intake.run_classification(req, step))
    assert result["requestType"] == "sales-order"
    assert result["source"] == "keyword rules"
    assert step.model_tier == "rules"
    assert len(step.tool_calls) == 1 and not step.tool_calls[0].ok
    assert hosted.await_args.args[2] == "corr-1"


@pytest.mark.parametrize("scenario_id,expected", [(None, "claim"), ("S1", "sales-order")])
def test_hosted_classification_respects_fixture_rules(monkeypatch, scenario_id, expected):
    monkeypatch.setattr(config, "FOUNDRY_INTAKE_AGENT", "r2p-intake")
    response = intake.ClassificationOut(requestType="claim", language="en", confidence=0.95)
    hosted = AsyncMock(return_value=LLMResult(ok=True, data=response, model="gpt-5-mini"))
    monkeypatch.setattr(intake.foundry, "hosted_classification", hosted)
    req = Request(request_id="r", message=Message(from_="a@example.test", subject="Order", body="Please deliver"),
                  correlation_id="corr-1", scenario_id=scenario_id)
    step = Step(step_id="s", name="classification", label="Classification", agent_id="intake-triage")
    result = asyncio.run(intake.run_classification(req, step))
    assert result["requestType"] == expected
    assert step.tool_calls[0].ok
