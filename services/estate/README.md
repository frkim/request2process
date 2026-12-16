# Simulated estate (`services/estate`)

Simulated third-party estate of the Request2Process demonstrator: a SAP-style **ERP**, a **CRM**, a **WMS**
and an **ITSM**, held in memory with deterministic synthetic seed data (seed `20261216`, "today" = real
current date at start-up or reset, relative dates are business days). Spec: `docs/demo/contract.md`
sections 1, 2 and 4.

## Run

```powershell
cd services\estate
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt      # protected feed via %APPDATA%\pip\pip.ini
.venv\Scripts\python -m pytest                      # 35 tests
.venv\Scripts\python -m uvicorn app.main:app --port 18001
```

Locally, use port **18001**: this Windows host reserves TCP 7921-8020. The container keeps port 8001
(`Dockerfile`, `EXPOSE 8001`). `ESTATE_TODAY=YYYY-MM-DD` optionally pins "today" (tests, rehearsals).

## Layout

| File | Role |
|----|----|
| `app/main.py` | FastAPI app (`app`): routes, CORS, `X-Correlation-Id` middleware, lifespan (MCP session manager), optional Azure Monitor |
| `app/seed.py` | Deterministic generator: 40 customers, 4 suppliers, 239 products, stock for 3 sites, 300 orders, invoices, POs, CRM, ITSM |
| `app/store.py` | In-memory store, record metadata (`_id`, `_updatedAt`, `_createdByAgent`), change tracking |
| `app/capabilities.py` | The 20 capabilities of contract 2.1, envelopes, idempotency, latency and failure injection |
| `app/screens.py` | `GET /systems/{system}/{collection}` projections (SAP field names on ERP screens, ≤ 9 columns) |
| `app/events.py` | asyncio pub/sub (one queue per subscriber) and the SSE stream |
| `app/mcp_server.py` | MCP server (`FastMCP`, streamable HTTP, stateless) at exactly `/mcp` (also `/mcp/`) |

## Endpoints

- `POST /capabilities/{capability}`: contract 2.1. Writes require `Idempotency-Key` (HTTP 400 `invalid`
  otherwise); a repeated key returns the stored result with `"replayed": true`. Unknown capability: 404.
  Business errors: HTTP 200 `ok: false`. Injected failure: HTTP 503 `unavailable`.
- `GET /catalog/skus`, `GET /systems`, `GET /systems/{system}/{collection}?limit=200`, `GET /events` (SSE),
  `POST /admin/reset`, `POST /admin/latency {ms}`, `POST /admin/failure {system, enabled}`, `GET /admin/state`,
  `GET /health`, `/mcp`.
- Extras: `GET /capabilities` (registry) and `GET /systems/{system}/{collection}/{id}` (full record).

## Notable seed records (contract section 4)

All values of section 4 exist as stated. Choices the contract leaves open:

- Order `4390` (C-10045) is `delivered`; invoice `INV-2026-08812` has 4 × `KBL-RO2V-3G2.5-100` at 112.40 and a
  freight line `FRAIS-TRANSPORT` 4 × 46.90 (delivery share per reel), so 2 damaged reels = 2 × (112.40 + 46.90) = 318.60.
- `PO-77810` (S-500, 2,000 × `VLT-ID40-30`, plant LYS) is confirmed for D+3 and pegged to `4510` (C-10078,
  delivery D+4) and `4512` (C-10045, delivery D+5); any new date later than those returns both as impacted.
- `4471` (C-10021, created D-3): shipped, ETA D+1, carrier TransAlp, `shipmentIds: ["TA-88213457"]`. `4502`: `picking` (WMS pick task `PK-4502`).
- `C-10150` contract carries `serviceContracts: [{contractId: "SVC-2026-031", eligibleServices: ["preventive-maintenance", "thermography"], ...}]`.
- Two generated customers are credit-blocked (`order.create` returns `blocked` for them).

## Behaviour notes and backward-compatible extensions

- `data` objects contain the contract fields plus additive fields (for example `currency`, `lines`,
  `matchScore`, `bySite`, `coversFullQuantity`, `impactedDetails`, `pickingStarted`). Every write returns `replayed`.
- `order.create` allocates `min(quantity, free)` per line at the line site (default: contract preferred site),
  records `backorderQty`, raises the customer exposure, adds a WMS pick task and a CRM interaction.
  Discontinued items are accepted (the workflow is expected to substitute them).
- `order.update` accepts `changes` with `lines` (upsert by `sku` or `lineNo`, quantity 0 removes), `removeSkus`,
  `deliveryDate`, `site`, `deliveryMode`, `clientReference`; other keys are kept in `otherChanges`.
  It returns `conflict` once the order is `shipped`/`delivered`/`invoiced`/`cancelled` and keeps status `picking` for 4502.
- `transfer.create` returns `conflict` when the source site lacks free stock; stock leaves the source on hand and
  appears as `inTransit` at the target. `slot.book` returns `conflict` for an already booked slot.
- `inventory.check` returns the uncapped free stock in `availableAtPreferred`; `promisedDate` is D+1 when fully
  available, otherwise the date reachable through a covering transfer (or D+5).
- Screens sort by `_updatedAt` (then insertion order) descending, so records just created or updated by agents are on
  top; items also carry `_updatedByAgent`.
- `POST /admin/reset` also clears latency, failures and idempotency keys, and emits an `estate.reset` SSE event
  (in addition to `estate.changed` events emitted on every write).
- MCP write tools use their `requestId` argument as the idempotency key.
- `requirements.txt` pins `mcp<2`: mcp 2.x removed `mcp.server.fastmcp.FastMCP` (renamed `MCPServer`).
- Telemetry: `azure-monitor-opentelemetry` is installed but imported and configured only when
  `APPLICATIONINSIGHTS_CONNECTION_STRING` is set; any failure only logs a warning.
