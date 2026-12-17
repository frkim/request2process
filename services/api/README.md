# Request2Process — workflow engine and control tower API (`services/api`)

FastAPI service (port 8000 in containers, **18000 locally**) that runs the governed agent team, the policy
engine, the request state machine and the control tower API of `docs/demo/contract.md` section 5.
All state is in memory; restarting the service or `POST /api/demo/reset` regenerates it.

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt     # protected feed configured in %APPDATA%\pip\pip.ini
$env:ESTATE_URL = "http://localhost:18001"; $env:PARTNERS_URL = "http://localhost:18002"   # defaults
.venv\Scripts\python -m uvicorn app.main:app --port 18000
```

Ports 7921–8020 are reserved on the reference Windows host, so local runs use 18000/18001/18002; containers keep
8000/8001/8002 (`ESTATE_URL=http://r2p-estate`, `PARTNERS_URL=http://r2p-partners`).

Optional environment: `FOUNDRY_OPENAI_ENDPOINT`, `FOUNDRY_ENDPOINT` (Prompt Shields), `FOUNDRY_PROJECT_ENDPOINT`,
`FOUNDRY_INTAKE_AGENT`, `FOUNDRY_EXTRACTION_AGENT`, `FOUNDRY_ORCHESTRATOR_AGENT`, `FOUNDRY_ASSISTANT_AGENT`,
`FOUNDRY_COMMUNICATION_AGENT` (Foundry hosted agents for the model-backed agents; unset = in-process model calls),
`MODEL_SMALL` / `MODEL_STANDARD` / `MODEL_REASONING`, `AZURE_CLIENT_ID`, `APPLICATIONINSIGHTS_CONNECTION_STRING`.
Without Foundry every agent uses its deterministic fallback, and the whole demo still works.
Demo knobs: `R2P_LIVE_TRAFFIC` (default true), `R2P_BACKGROUND_TASKS`, `R2P_SEED_HISTORY`,
`R2P_CLARIFICATION_REMINDER_SEC` / `R2P_CLARIFICATION_CLOSE_SEC` (120/240 s at demoSpeed 1), `R2P_BLOCKED_AFTER_SEC` (180),
`R2P_S6_AUTO_CLEAR_SEC` (90).

## Tests

```powershell
.venv\Scripts\python -m pytest tests\test_unit.py          # no dependencies
.venv\Scripts\python -m pytest tests\test_scenarios_e2e.py # needs estate on 18001 and partners on 18002
```

## Modules (`app/`)

| Module | Role |
|----|----|
| `main.py` | FastAPI app, lifespan (history seeding, alert monitor, estate probes, SSE forwarders, live traffic, KPI publisher, Foundry probe), problem details |
| `config.py` | Environment variables (contract section 1) |
| `models.py` | Pydantic v2 models, camelCase aliases (contract 5.1) |
| `store.py`, `audit.py`, `bus.py` | In-memory state, SHA-256 hash-chained audit trail, pub/sub for `/api/stream` |
| `statemachine.py` | Request lifecycle (tech spec 7) with documented pack sub-paths; illegal transitions raise |
| `workflow.py` | Step runner with checkpoints, fan-out of validation + availability, approvals, escalation, clarification loop, commands, intake and duplicate detection |
| `capabilities.py` | Estate REST capabilities and partner agents over A2A JSON-RPC (agent cards) with MCP-style fallback; `X-Correlation-Id`, `Idempotency-Key`, retries with exponential backoff, ToolCall recording |
| `foundry.py` | Azure OpenAI (Entra ID, JSON mode, schema validation + one repair, 20 s timeout, circuit breaker, cost per step) and Prompt Shields |
| `policy.py` | Profiles, pack, policy document, compliance profile, effective ceiling, routing with reasons, policy hash |
| `agents/` | One module per agent (intake, extraction, context, validation, availability, sourcing, orchestrator, approval/business assistant, execution, communication, order status, claim, order change, supplier confirmation, scheduling) |
| `scenarios.py` | Fixtures S1–S11 (+ S1 `en`/`es`, S5 `spoof`) |
| `history.py`, `traffic.py` | ~95 seeded requests over 7 days; live background traffic from the estate catalogue and non-key accounts |
| `alerts.py`, `kpis.py`, `assistant.py` | Alerts engine (SLA, blocked, step failed, agent degraded, safety), KPIs, grounded Q&A |
| `estate_link.py`, `settings_service.py` | Health probes, `estate.changed` forwarding, screen proxy, reset; settings propagation (latency, failures) |
