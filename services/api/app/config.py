"""Environment configuration (contract section 1)."""
from __future__ import annotations

import os

VERSION = "1.0.0"
SERVICE = "api"
SEED = 20261216


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def _flag(name: str, default: bool) -> bool:
    value = _env(name)
    if value is None:
        return default
    return value.lower() in ("1", "true", "yes", "on")


# Local defaults use 1800x because this host reserves 7921-8020; containers/Azure set the env vars (ports 8000-8002).
ESTATE_URL = (_env("ESTATE_URL", "http://localhost:18001") or "").rstrip("/")
PARTNERS_URL = (_env("PARTNERS_URL", "http://localhost:18002") or "").rstrip("/")
FOUNDRY_OPENAI_ENDPOINT = _env("FOUNDRY_OPENAI_ENDPOINT")
FOUNDRY_ENDPOINT = _env("FOUNDRY_ENDPOINT")
FOUNDRY_PROJECT_ENDPOINT = _env("FOUNDRY_PROJECT_ENDPOINT")
FOUNDRY_INTAKE_AGENT = _env("FOUNDRY_INTAKE_AGENT")
FOUNDRY_EXTRACTION_AGENT = _env("FOUNDRY_EXTRACTION_AGENT")
FOUNDRY_ORCHESTRATOR_AGENT = _env("FOUNDRY_ORCHESTRATOR_AGENT")
FOUNDRY_ASSISTANT_AGENT = _env("FOUNDRY_ASSISTANT_AGENT")
FOUNDRY_COMMUNICATION_AGENT = _env("FOUNDRY_COMMUNICATION_AGENT")
MODEL_SMALL = _env("MODEL_SMALL", "gpt-5-mini")
MODEL_STANDARD = _env("MODEL_STANDARD", "gpt-5-mini")
MODEL_REASONING = _env("MODEL_REASONING", "gpt-5-mini")
AZURE_CLIENT_ID = _env("AZURE_CLIENT_ID")
APPLICATIONINSIGHTS_CONNECTION_STRING = _env("APPLICATIONINSIGHTS_CONNECTION_STRING")
OPENAI_API_VERSION = _env("OPENAI_API_VERSION", "2024-10-21")

# Demo knobs (not part of the contract, safe defaults)
BACKGROUND_TASKS = _flag("R2P_BACKGROUND_TASKS", True)
LIVE_TRAFFIC_DEFAULT = _flag("R2P_LIVE_TRAFFIC", True)
SEED_HISTORY = _flag("R2P_SEED_HISTORY", True)
# Clarification reminder / close delays in seconds at demoSpeed 1 (FR-38, demo-compressed)
CLARIFICATION_REMINDER_SEC = float(_env("R2P_CLARIFICATION_REMINDER_SEC", "120") or 120)
CLARIFICATION_CLOSE_SEC = float(_env("R2P_CLARIFICATION_CLOSE_SEC", "240") or 240)
# "No progress for 30 minutes" compressed for the demo
BLOCKED_AFTER_SEC = float(_env("R2P_BLOCKED_AFTER_SEC", "180") or 180)
S6_AUTO_CLEAR_SEC = float(_env("R2P_S6_AUTO_CLEAR_SEC", "90") or 90)
MAX_REQUESTS = int(_env("R2P_MAX_REQUESTS", "400") or 400)

SHARED_MAILBOX = "adv@contoso-demo.example"
SUPPLY_MAILBOX = "achats@contoso-demo.example"
SERVICE_MAILBOX = "service@contoso-demo.example"
DISTRIBUTOR_NAME = "Contoso Distribution"

MODELS = {"small": MODEL_SMALL, "multimodal": MODEL_STANDARD, "standard": MODEL_STANDARD, "reasoning": MODEL_REASONING}
