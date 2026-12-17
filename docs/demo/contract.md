# Request2Process demonstrator: integration contract

This document is the single source of truth shared by every component of the demonstrator
(MVP of the technical specification). It fixes service boundaries, ports, environment variables,
HTTP contracts, data shapes and the notable seed records that scenario fixtures depend on.
All data is synthetic and held **in memory**; restarting a service or calling a reset endpoint
regenerates it deterministically (seed `20261216`).

## 1. Services

| Service | Folder | Local port | Container app name | Ingress | Role |
|----|----|----|----|----|----|
| Control tower web | `web/` | 5173 (Vite dev) / 80 (nginx) | `r2p-web` | external | React control tower; nginx proxies `/api/*` to `r2p-api` |
| Workflow and control tower API | `services/api/` | 8000 | `r2p-api` | internal | Workflow engine, agents, policy engine, Foundry calls, control tower API, SSE |
| Simulated estate | `services/estate/` | 8001 | `r2p-estate` | internal | Simulated ERP (SAP-style), CRM, WMS, ITSM; capability endpoints; MCP server; scenario controls |
| Partner agents | `services/partners/` | 8002 | `r2p-partners` | internal | Simulated supplier agent and carrier agent (A2A JSON-RPC) with an MCP-style fallback route |
| Foundry hosted agents | `services/hosted-agents/` | 8088 | `<prefix>-<role>` in Foundry Agent Service | Foundry endpoint | One image, one hosted agent per model-backed role (`R2P_AGENT_ROLE`) |

All back-end services are Python 3.12 + FastAPI + uvicorn, run with **exactly one replica**
(state is in memory). Each has `requirements.txt`, `Dockerfile`, `app/main.py` exposing `app`,
and `GET /health` returning `{"status":"ok","service":"<name>","version":"1.0.0"}`.

Packages are installed through the Microsoft protected feeds only:
pip `https://packagefeedproxy.microsoft.io/pypi/simple`, npm `https://packagefeedproxy.microsoft.io/npm/`.
Dockerfiles set `ENV PIP_INDEX_URL=https://packagefeedproxy.microsoft.io/pypi/simple`; `web/.npmrc`
sets `registry=https://packagefeedproxy.microsoft.io/npm/`.

### Environment variables

| Variable | Used by | Local default | Azure value |
|----|----|----|----|
| `ESTATE_URL` | api | `http://localhost:8001` | `http://r2p-estate` |
| `PARTNERS_URL` | api | `http://localhost:8002` | `http://r2p-partners` |
| `FOUNDRY_OPENAI_ENDPOINT` | api | unset (LLM disabled, deterministic fallbacks) | `https://<account>.openai.azure.com/` |
| `FOUNDRY_ENDPOINT` | api | unset | `https://<account>.cognitiveservices.azure.com/` (Prompt Shields) |
| `FOUNDRY_PROJECT_ENDPOINT` | api | unset | `https://<account>.services.ai.azure.com/api/projects/<project>` |
| `FOUNDRY_INTAKE_AGENT` | api | unset (in-process model call) | `r2p-intake` (classification) |
| `FOUNDRY_EXTRACTION_AGENT` | api | unset (in-process model call) | `r2p-extraction` (line extraction) |
| `FOUNDRY_ORCHESTRATOR_AGENT` | api | unset (in-process model call) | `r2p-orchestrator` (proposal justification, escalation case file) |
| `FOUNDRY_ASSISTANT_AGENT` | api | unset (in-process model call) | `r2p-assistant` (approver edit mapping, employee questions) |
| `FOUNDRY_COMMUNICATION_AGENT` | api | unset (in-process model call) | `r2p-communication` (reply polishing) |
| `MODEL_SMALL` / `MODEL_STANDARD` / `MODEL_REASONING` | api | `gpt-5-mini` / `gpt-5-mini` / `gpt-5-mini` | deployment names |
| `AZURE_CLIENT_ID` | api | unset (DefaultAzureCredential uses az login) | client id of the user-assigned identity |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | all back ends | unset | from Application Insights |
| `API_UPSTREAM` | web (nginx) | n/a | `http://r2p-api` |

Authentication to Foundry uses Entra ID only (`DefaultAzureCredential`, scope
`https://cognitiveservices.azure.com/.default`); no API keys anywhere.
Hosted agents are called on `POST {FOUNDRY_PROJECT_ENDPOINT}/agents/{name}/endpoint/protocols/openai/responses?api-version=v1`
with scope `https://ai.azure.com/.default`, `X-Correlation-Id` and body `{"input": "<json>", "store": false}`, where
`<json>` is `{"task", "correlationId", "input"}`. Each role accepts only its tasks: intake `classify`, extraction
`extract`, orchestrator `justify` and `case-file`, assistant `map-edit` and `ask`, communication `polish`. The single
output text is `{"task", "output", "model", "tokensIn", "tokensOut"}`; `output` is a JSON object for `classify`,
`extract` and `map-edit`, otherwise a string, and the API validates it. If a configured hosted agent is unavailable or
returns invalid output, the step keeps its deterministic fallback. Hosted agents only call the project model: no
business tools and no writes. Rule-based agents (context, validation, policy engine, execution and the other
capability-driven agents) stay in the API, which remains the only writer.

### Cross-cutting HTTP rules

- Every call carries `X-Correlation-Id`; services echo it back and log it.
- Write capabilities require `Idempotency-Key`; repeating a key returns the original result with `"replayed": true`.
- Business errors: HTTP 200 with `{"ok": false, "error": {"code": "...", "message": "..."}}`.
  Codes: `not_found`, `invalid`, `conflict`, `blocked`, `unavailable`.
  An injected failure returns **HTTP 503** with `{"ok": false, "error": {"code": "unavailable", ...}}`.
- Successful capability call: HTTP 200 with `{"ok": true, "data": {...}, "system": "erp", "latencyMs": 12}`.
- Control tower API errors use problem details: `{"type","title","status","detail"}` with 400/403/404/409/422.

## 2. Simulated estate (`services/estate`, port 8001)

### 2.1 Capability endpoint

`POST /capabilities/{capability}` with a JSON body of arguments. The estate implements:

| Capability | System | Side effect | Arguments | `data` returned |
|----|----|----|----|----|
| `party.resolve` | crm | none | `{address}` (email, case-insensitive, exact match on the verified address) | `{partyId, name, type, entity, language, segment, verified: true, contactName, accountManager}` or error `not_found` |
| `contract.get` | erp | none | `{partyId}` | `{contractId, priceListId, paymentTerms, incoterm, currency, allowAutoSubstitution, acceptsPartialDelivery, preferredSite, slaHours, tier}` |
| `history.get` | crm | none | `{partyId}` | `{orders: [{orderId, date, value, status}], openCases, lifetimeValue, lastContactAt}` |
| `product.search` | erp | none | `{reference?, ean?, query?}` | `{items: [{sku, ean, description, brand, category, unit, packSize, listPrice, status: "active"\|"discontinued", successorSku}]}` (best matches first, max 5) |
| `product.find_substitutes` | erp | none | `{sku}` | `{substitutes: [{sku, description, compatibility (0..1), priceDelta, declaredCompatible: true}]}` |
| `inventory.check` | wms | none | `{lines: [{sku, quantity}], preferredSite}` | `{lines: [{sku, requested, bySite: {LYS, PNO, MRS}, preferredSite, availableAtPreferred, shortfall, promisedDate}]}` (free stock = on hand − allocated) |
| `sourcing.options` | wms | none | `{sku, quantity, targetSite}` | `{options: [{fromSite, available, transferCost, leadTimeDays}]}` |
| `price.get` | erp | none | `{partyId, skus: [..]}` | `{prices: [{sku, contractPrice, listPrice, currency: "EUR"}]}` |
| `credit.get` | erp | none | `{partyId}` | `{creditLimit, exposure, available, status: "ok"\|"blocked", currency}` |
| `order.search` | erp | none | `{partyId?, orderId?}` | `{orders: [{orderId, partyId, date, value, status, lines: [...], deliveryDate, site, shipmentIds}]}` |
| `order.create` | erp | commit | `{partyId, lines: [{sku, quantity, unitPrice, site, promisedDate}], clientReference, deliveryMode: "single"\|"split", requestId}` | `{orderId, status: "created", value, replayed}` (compensation: `order.cancel`) |
| `order.cancel` | erp | commit | `{orderId, reason}` | `{orderId, status: "cancelled"}` |
| `order.update` | erp | commit | `{orderId, changes: {...}, requestId}` | `{orderId, status}` |
| `transfer.create` | wms | commit | `{sku, quantity, fromSite, toSite, clientReference, requestId}` | `{transferId, eta, replayed}` |
| `invoice.get` | erp | none | `{invoiceId?, orderId?}` | `{invoices: [{invoiceId, orderId, partyId, date, lines, total}]}` |
| `credit_note.propose` | erp | draft | `{invoiceId, amount, reason, requestId}` | `{creditNoteId, status: "draft"}` |
| `purchase_order.update` | erp | commit | `{poId, newDate, newQuantity?, requestId}` | `{poId, status, impactedOrders: [orderId]}` |
| `purchase_order.impact` | erp | none | `{poId, newDate}` | `{poId, currentDate, newDate, impactedOrders: [orderId], impactedDetails: [{orderId, partyId, customerName, deliveryDate, quantity}]}` (read-only preview used before approval) |
| `ticket.create` | itsm | commit | `{title, description, requestId, category}` | `{ticketId}` |
| `schedule.slots` | itsm | none | `{partyId, serviceType}` | `{slots: [{slotId, start, end, technician}]}` |
| `slot.book` | itsm | commit | `{slotId, partyId, requestId}` | `{bookingId, slotId}` |

### 2.2 Screens, events and controls

- `GET /systems` → `[{system: "erp", label: "ERP (SAP-style)", collections: ["customers","products","orders","invoices","credit-notes","purchase-orders"]}, {system:"crm", collections:["accounts","interactions"]}, {system:"wms", collections:["stock","transfers","picking"]}, {system:"itsm", collections:["tickets","slots"]}]`
- `GET /systems/{system}/{collection}?limit=200` → `{columns: [{key, label}], items: [ {...record, "_id": "...", "_updatedAt": iso, "_createdByAgent": bool} ]}`; newest first; records use SAP-style field names on ERP screens (for example `VBELN`, `KUNNR`, `MATNR`, `NETWR`, `WAERK`, `ERDAT`).
- `GET /events` → SSE stream, event `estate.changed` with `{system, collection, id, action: "created"|"updated", at}`; `: ping` every 15 s.
- `POST /admin/reset` → regenerate seed data; returns `{ok: true, durationMs}`.
- `POST /admin/latency` `{ms}` → add latency to every capability call.
- `POST /admin/failure` `{system: "erp"|"wms"|"crm"|"itsm", enabled: bool}` → while enabled, capabilities of that system return HTTP 503 `unavailable`.
- `GET /admin/state` → `{latencyMs, failures: {erp: false, ...}, counts: {...}}`.
- `/mcp` → MCP server (streamable HTTP, official `mcp` Python SDK `FastMCP`) exposing every capability of 2.1 as a tool named with `_` instead of `.` (for example `party_resolve`). The workflow uses the REST capability endpoint; the MCP endpoint exists for agent tooling and governance demos.

## 3. Partner agents (`services/partners`, port 8002)

Two agents, each with an A2A agent card and JSON-RPC endpoint, plus an equivalent MCP-style route.

| Agent | Card | A2A endpoint | Skills |
|----|----|----|----|
| Supplier agent "Voltis Industrie" (`S-500`) | `GET /supplier/.well-known/agent-card.json` | `POST /supplier/a2a` | `quote`, `confirm_po` |
| Carrier agent "TransAlp Logistique" | `GET /carrier/.well-known/agent-card.json` | `POST /carrier/a2a` | `delivery_options`, `book`, `track`, `proof_of_delivery` |

A2A request (JSON-RPC 2.0, method `message/send`):

```json
{"jsonrpc":"2.0","id":"1","method":"message/send","params":{"message":{"role":"user","messageId":"m-1",
 "parts":[{"kind":"data","data":{"skill":"quote","sku":"VLT-DJ16-1P","quantity":500,"deliverTo":"LYS","requestId":"REQ-..."}}]}}}
```

A2A response: `{"jsonrpc":"2.0","id":"1","result":{"kind":"message","role":"agent","messageId":"...","parts":[{"kind":"data","data":{...skill result...}}]}}`.
Errors: JSON-RPC `error` object `{code, message, data: {code: "unavailable"|...}}`; an injected failure returns HTTP 503.

MCP fallback route: `POST /capabilities/{capability}` with the same arguments, returning the same `data`
in the estate envelope. Capabilities: `supplier.quote`, `supplier.confirm_po`, `carrier.options`,
`carrier.book`, `carrier.track`, `carrier.pod`. Both routes must return identical results for the same input.

| Skill / capability | Arguments | Result |
|----|----|----|
| `quote` / `supplier.quote` | `{sku, quantity, deliverTo}` | `{quoteId, sku, quantity, unitPrice, currency, deliveryDate, leadTimeDays, validUntil}` |
| `confirm_po` / `supplier.confirm_po` | `{poId}` | `{poId, confirmedDate, quantity, status}` |
| `delivery_options` / `carrier.options` | `{fromSite, toPostalCode, weightKg, parcels, splitAllowed, readyDates: [iso date, ...]}` | `{options: [{optionId, mode: "single"\|"split", shipments: [{date, cost}], totalCost, deliveryDate}]}` |
| `book` / `carrier.book` | `{optionId, requestId, orderId, clientReference}` | `{bookingId, trackingNumbers: [..], replayed}` |
| `track` / `carrier.track` | `{orderId?, trackingNumber?}` | `{shipments: [{trackingNumber, orderId, status, eta, events: [{at, location, status}]}]}` |
| `proof_of_delivery` / `carrier.pod` | `{orderId}` | `{orderId, deliveredAt, signedBy, reservation: string\|null}` |

Screens and controls: `GET /systems` (`supplier`: `quotes`, `confirmations`; `carrier`: `bookings`, `shipments`),
`GET /systems/{system}/{collection}`, `GET /events` (SSE `estate.changed`), `POST /admin/reset`,
`POST /admin/latency`, `POST /admin/failure` `{system: "supplier"|"carrier", enabled}`. Same envelopes as the estate.

## 4. Notable seed records (scenario fixtures depend on them)

"Today" is the real current date at service start; relative dates (D+1, D+2) are business days from today.
Sites: `LYS` Lyon Saint-Priest, `PNO` Paris-Nord Gonesse, `MRS` Marseille Vitrolles. Currency EUR.
Brands are fictional: Voltis, Ampera, Lumexa, Kabelor. Generate ~40 customers, ~220 products,
~300 historical orders, stock for every product on every site, ~60 CRM interactions, ~25 ITSM tickets around these.

| Party | Name | Verified address | Lang | Entity | Notes |
|----|----|----|----|----|----|
| `C-10021` | Électricité Martin SARL | `commandes@elec-martin.example` | fr | FR01 | Key account; credit limit 150,000, exposure 42,300; owns order `4471` (shipped, carrier TransAlp, tracking `TA-88213457`, ETA D+1) and order `4502` (status `picking`, used by S10) |
| `C-10045` | Bati-Pro Distribution | `achats@batipro.example` | fr | FR01 | S2; invoice `INV-2026-08812` for order `4390` (S9 claim: 2 damaged cable reels `KBL-RO2V-3G2.5-100`, 2 × 112.40 + delivery share → credit note 318.60) |
| `C-10078` | Installelec Rhône | `appro@installelec-rhone.example` | fr | FR01 | S3; preferred site LYS; postal code 69800; acceptsPartialDelivery true; allowAutoSubstitution false; credit limit 250,000, exposure 61,000 |
| `C-10112` | Habitat Énergie Services | `commandes@habitat-energie.example` | fr | FR01 | S4; credit limit 60,000, exposure 48,000 → available 12,000 |
| `C-10150` | Groupe Hospitalier Saint-Luc | `services.techniques@gh-saintluc.example` | fr | FR01 | S7; maintenance contract `SVC-2026-031` (eligible for preventive maintenance of switchboards) |
| `C-20003` | Instalaciones Levante S.L. | `pedidos@inst-levante.example` | es | ES01 | S1 Spanish variant |
| `C-30007` | Northbridge Facilities Ltd | `orders@northbridge-fm.example` | en | FR01 | S1 English variant |
| `S-500` | Voltis Industrie (supplier) | `adv@voltis-industrie.example` | fr | FR01 | S11; purchase order `PO-77810` (2,000 × `VLT-ID40-30`), confirmed date slips by 6 days; impacts customer orders `4510`, `4512` |

All key customers above (except S4) have enough available credit for their scenario orders.
S5 spoof sender: display name "Électricité Martin SARL", address `elec-martin.orders@mail-secure.example` (not in the master).

| SKU | Description | Unit / pack | List price | Notes |
|----|----|----|----|----|
| `VLT-DJ16-1P` | Disjoncteur modulaire 1P+N 16A courbe C 6kA | PCE / 12 | 9.80 | S3: free stock LYS 0, PNO 500, MRS 120; contract price for C-10078 8.45; supplier quote 500 delivered to LYS at D+2 at 7.90; transfer PNO→LYS cost 180, lead time 1 day |
| `AMP-DJ16-1P` | Disjoncteur 1P+N 16A courbe C 6kA (Ampera) | PCE / 12 | 10.15 | Declared compatible substitute of `VLT-DJ16-1P` (compatibility 0.97); LYS free stock 2,400 |
| `KBL-RO2V-3G2.5-100` | Câble R2V 3G2,5 mm² couronne 100 m | ROL / 1 | 128.00 | S2: contract price C-10045 112.40 (requested 114.42 → +1.8%) |
| `VLT-ID40-30` | Interrupteur différentiel 2P 40A 30mA type AC | PCE / 6 | 46.50 | S2: contract price C-10045 39.90 (requested 40.94 → +2.6%); S11 PO item |
| `LMX-PL600-40W` | Dalle LED 600×600 40W 4000K | PCE / 4 | 54.00 | **Discontinued**, successor `LMX-PL600-36W-G2` |
| `LMX-PL600-36W-G2` | Dalle LED 600×600 36W 4000K UGR<19 G2 | PCE / 4 | 52.00 | Successor, available, declared compatible (0.95) |
| `KBL-ICTA-20-100` | Gaine ICTA 20 mm couronne 100 m | ROL / 1 | 38.90 | Common item |

The estate also exposes `GET /catalog/skus` returning `{items: [{sku, description, unit, packSize, listPrice, status}]}` so the API can
build realistic background traffic and the 38-line S3 PDF from real catalogue items.
Contract prices exist for every key customer and every product (generated as list × (0.82..0.92); the
explicit values above override). Every S1 and S3 line other than `VLT-DJ16-1P` must have enough free stock at the preferred site
(guarantee: all `active` products have ≥ 300 free units at every site except the explicit S3 values).

Order identifiers are numeric strings (`4390`, `4471`, `4502`, `4510`, `4512`; new orders from `4600` upward).
Transfers `TR-…`, invoices `INV-2026-…`, credit notes `CN-2026-…`, tickets `INC-…`, carrier bookings `BK-…`, quotes `Q-…`.

## 5. Control tower API (`services/api`, port 8000, prefix `/api`)

All JSON uses camelCase. Timestamps are ISO 8601 UTC. Demo identity headers on every call:
`X-Demo-User` (default `supervisor@contoso-demo.example`) and `X-Demo-Role`
(`viewer`, `operator`, `approver`, `owner`, `admin`, `auditor`; default `admin`).

### 5.1 Types (TypeScript notation, the front end copies these into `web/src/api/types.ts`)

```ts
export type State = 'Received'|'Qualified'|'Rejected'|'Extracted'|'Enriched'|'Checked'|'ProposalReady'
  |'AwaitingRequester'|'AwaitingApproval'|'Escalated'|'Executing'|'Executed'|'Failed'|'Replied'|'Closed';
export type RequestType = 'sales-order'|'order-change'|'order-status-query'|'claim'|'supplier-confirmation'|'service-request'|'off-topic';
export type ProcessPattern = 'fulfil'|'inform'|'investigate'|'schedule'|'approve';
export type AutonomyLevel = 'autonomous'|'simple-approval'|'expert-approval'|'escalation';
export type Channel = 'email'|'teams'|'portal'|'api'|'a2a';
export type RequesterType = 'business-customer'|'supplier'|'employee'|'partner-agent'|'unknown';
export type SlaStatus = 'ok'|'at-risk'|'breached';
export type Role = 'viewer'|'operator'|'approver'|'owner'|'admin'|'auditor';
export type ModelTier = 'rules'|'small'|'multimodal'|'standard'|'reasoning';

export interface Requester { name: string; address: string; displayName: string; type: RequesterType; partyId: string|null; verified: boolean; }

export interface RequestSummary {
  requestId: string;                 // "REQ-2026-000123"
  subject: string;
  requester: Requester;
  channel: Channel; requestType: RequestType; processPattern: ProcessPattern;
  workstream: 'order-to-cash'|'service'|'procure-to-pay';
  entity: string;                    // FR01, ES01
  state: State; autonomyLevel: AutonomyLevel|null;
  priority: 'low'|'normal'|'high'|'urgent';
  value: number|null; currency: 'EUR';
  language: 'fr'|'en'|'es';
  receivedAt: string; updatedAt: string; closedAt: string|null;
  ageSeconds: number; slaStatus: SlaStatus; slaDueAt: string|null;
  owner: string|null;
  scenarioId: string|null;           // "S1".."S11", null for background traffic and history
  currentStep: string|null;          // label of the running/waiting step
  progress: number;                  // 0..1
  lineCount: number; findingCount: number;
  touchless: boolean|null;
  sorReference: string|null;         // e.g. "ERP order 4601"
  profileId: string;
}

export interface Attachment { name: string; contentType: string; sizeBytes: number; pages: number|null; text: string; }
export interface ThreadMessage { messageId: string; direction: 'inbound'|'outbound'; from: string; to: string; subject: string; body: string; at: string; language: string;
  kind: 'request'|'reply'|'clarification'|'reminder'|'holding'|'escalation'; requestId: string|null; }

export interface ToolCall { capability: string; route: 'mcp'|'a2a'|'rest'; target: string; at: string; durationMs: number; ok: boolean; summary: string; }
export interface Step {
  stepId: string; name: string; label: string; agentId: string;
  status: 'pending'|'running'|'succeeded'|'failed'|'skipped'|'waiting';
  startedAt: string|null; endedAt: string|null; durationMs: number|null;
  outcome: string|null; confidence: number|null; costEur: number;
  modelTier: ModelTier; model: string|null; toolCalls: ToolCall[]; attempts: number; error: string|null;
}
export interface RequestLine {
  lineNo: number; requestedRef: string|null; requestedDescription: string;
  resolvedSku: string|null; resolvedDescription: string|null;
  quantity: number; unit: string; requestedPrice: number|null; contractPrice: number|null;
  requestedDate: string|null; promisedDate: string|null; site: string|null;
  availability: 'available'|'partial'|'unavailable'|'unknown'; confidence: number;
  status: 'pending'|'ok'|'substituted'|'reallocated'|'split'|'backordered'|'needs-approval'|'rejected'|'confirmed';
  note: string|null; changedByStep: string|null;
}
export interface Finding {
  findingId: string;
  type: 'price_variance'|'credit_limit'|'stock_shortfall'|'missing_data'|'reference_mismatch'|'discontinued_item'|'safety'
    |'unverified_requester'|'duplicate'|'technical'|'packaging_unit'|'evidence'|'order_status'|'supplier_delay';
  severity: 'low'|'medium'|'high'|'critical'; raisedBy: string; lineNo: number|null; message: string;
  data: Record<string, unknown>; resolution: string|null;
}
export interface ProposalOption { optionId: string; label: string;
  kind: 'standard'|'transfer'|'split-delivery'|'substitution'|'credit-note'|'reply-only'|'po-update'|'slot-booking'|'change'|'escalation';
  costEur: number; leadTimeDays: number; deliveryDate: string|null; impact: string; selected: boolean; score: number; details: string[]; }
export interface Proposal { proposalId: string; version: number; createdAt: string; summary: string; selected: ProposalOption; alternatives: ProposalOption[];
  confidence: number; justification: string; citedFindings: string[]; dataUsed: string[]; totalValue: number|null;
  autonomyLevel: AutonomyLevel; routingReasons: string[]; editInstruction: string|null; }
export interface Decision { decisionId: string; at: string; actorType: 'agent'|'human'|'system'; actorId: string;
  action: 'auto-approve'|'approve'|'edit'|'reject'|'escalate'|'retry'|'cancel'|'reassign'|'comment'|'replay'; reason: string; edits: string|null; }
export interface Transition { at: string; from: State|null; to: State; actorId: string; reason: string; }
export interface PartnerExchange { at: string; partner: 'supplier'|'carrier'; capability: string; route: 'a2a'|'mcp';
  request: Record<string, unknown>; response: Record<string, unknown>; acceptedTerms: string|null; withinPolicy: boolean; }
export interface Outcome { sorReferences: {system: string; type: string; id: string}[]; replyMessageId: string|null;
  processingSeconds: number; humanWaitSeconds: number; touchless: boolean; }
export interface ApprovalInfo { approverGroup: string; level: AutonomyLevel; requestedAt: string; dueAt: string; slaStatus: SlaStatus;
  reminderSent: boolean; reassignedTo: string|null; card: Record<string, unknown>; /* Adaptive Card JSON as sent to Teams */ }

export interface RequestDetail extends RequestSummary {
  message: { from: string; displayName: string; to: string; subject: string; body: string; receivedAt: string; threadId: string; attachments: Attachment[] };
  thread: ThreadMessage[];
  lines: RequestLine[]; steps: Step[]; findings: Finding[];
  proposal: Proposal|null; proposalHistory: Proposal[];
  decisions: Decision[]; transitions: Transition[]; partnerExchanges: PartnerExchange[];
  outcome: Outcome|null; approval: ApprovalInfo|null;
  versions: { profileVersion: string; packVersion: string; policyVersion: string; policyHash: string };
  correlationId: string; costEur: number; processingSeconds: number|null; humanWaitSeconds: number;
  comments: { at: string; user: string; text: string }[];
}

export interface Kpis {
  touchlessRate: number; medianProcessingSeconds: number; blockedRequests: number; blockedValue: number;
  escalationRate: number; requestsToday: number; inFlight: number; awaitingApproval: number;
  autonomousAnswerRate: number; costPerRequestEur: number; hoursSaved: number; valueProtectedEur: number;
  byState: Partial<Record<State, number>>; byType: Partial<Record<RequestType, number>>; byChannel: Partial<Record<Channel, number>>;
  throughput: { t: string; received: number; completed: number }[];   // last 24 buckets of 15 minutes
}

export interface AgentInfo { id: string; name: string; role: string; modelTier: ModelTier; model: string|null;
  hostedAgent: string|null;   // Foundry hosted agent serving the model calls; null = runs in the API
  autonomy: 'read_only'|'propose_only'|'write'; tools: string[]; manifestVersion: string;
  calls: number; errors: number; errorRate: number; avgLatencyMs: number; p95LatencyMs: number; escalations: number;
  costEur: number; health: 'healthy'|'degraded'|'down'; lastActiveAt: string|null; }

export interface Alert { alertId: string; type: 'sla-at-risk'|'sla-breached'|'request-blocked'|'step-failed'|'agent-degraded'|'safety-event';
  severity: 'info'|'warning'|'critical'; requestId: string|null; agentId: string|null; title: string; detail: string;
  raisedAt: string; acknowledged: boolean; recipients: string[]; }

export interface AuditRecord { seq: number; at: string; requestId: string|null; actorType: 'agent'|'human'|'system'; actorId: string;
  action: string; detail: string; reason: string|null; inputs: Record<string, unknown>|null; prevHash: string; hash: string; }

export interface Settings { a2aEnabled: boolean; llmEnabled: boolean; demoSpeed: number; liveTraffic: boolean; liveTrafficIntervalSec: number;
  activeProfile: string; autonomyPaused: Partial<Record<RequestType, boolean>>; estateLatencyMs: number;
  failures: { erp: boolean; wms: boolean; crm: boolean; supplier: boolean; carrier: boolean }; }

export interface Profile { id: string; version: string; label: string; description: string; autonomyCeiling: 'assist'|'human-in-the-loop'|'human-on-the-loop'|'autonomous';
  compliance: string; requesterTone: string; thresholds: { autonomousMaxValue: number; simpleApprovalMaxValue: number; maxPriceVariancePctSimple: number; minExtractionConfidence: number }; }

export interface Scenario { id: string; title: string; useCase: string; description: string; priority: 'MVP'|'V1'|'V2';
  expected: string; variants: string[]; lastRequestId: string|null; }

export interface Health { status: 'ok'|'degraded'; version: string; foundry: { enabled: boolean; connected: boolean; endpoint: string|null; project: string|null; models: Record<string,string> };
  contentSafety: { enabled: boolean; connected: boolean }; estate: 'up'|'down'; partners: 'up'|'down'; startedAt: string; }
```

### 5.2 Endpoints

| Method and path | Body / query | Response |
|----|----|----|
| `GET /api/health` | | `Health` |
| `GET /api/requests` | `state, requestType, channel, requesterType, processPattern, autonomyLevel, entity, workstream, slaStatus, q, limit (default 200)` | `{items: RequestSummary[], total}` newest first |
| `GET /api/requests/{id}` | | `RequestDetail` |
| `POST /api/requests/{id}/commands` | `{command: 'approve'|'edit'|'reject'|'retry'|'reassign'|'cancel'|'comment'|'replay', reason: string, instruction?: string, assignee?: string}` | `RequestDetail`; 403 if role forbids, 409 if state forbids, 422 if `reason` empty |
| `GET /api/approvals` | | `{items: RequestSummary[]}` (AwaitingApproval, Escalated, Failed) |
| `GET /api/alerts` | `acknowledged?` | `{items: Alert[]}` newest first |
| `POST /api/alerts/{id}/ack` | | `Alert` |
| `GET /api/kpis` | | `Kpis` |
| `GET /api/agents` | | `{items: AgentInfo[]}` |
| `GET /api/audit` | `requestId?, limit (default 300)` | `{records: AuditRecord[], chainValid: boolean}` newest first |
| `GET /api/config` | | `{profiles: Profile[], activeProfile: string, pack: {id, version, requestTypes, requiredCapabilities, optionalCapabilities, languages}, policy: {version, hash, document (object)}, compliance: {id, version, ceilings, requirements}, bindings: Record<string,string>}` |
| `GET /api/settings` / `PUT /api/settings` | partial `Settings` | `Settings` (PUT propagates latency and failures to estate and partners) |
| `POST /api/autonomy/{requestType}` | `{paused: boolean, reason: string}` | `Settings`; role `owner` or `admin` |
| `GET /api/scenarios` | | `{items: Scenario[]}` |
| `POST /api/scenarios/{id}/run` | `{variant?: string, profile?: string}` | `{requestId}` |
| `POST /api/demo/reset` | | `{ok: true, durationMs}` (resets estate, partners, requests, alerts, audit, settings, re-seeds history) |
| `POST /api/intake/test` | `{channel, from, displayName, subject, body, attachments: [{name, contentType, text}], threadId?}` | `{requestId, duplicate: boolean, linkedTo: string|null}` |
| `POST /api/assistant/ask` | `{question, language: 'fr'|'en'}` | `{answer (markdown), references: [{requestId, label}], grounded: boolean, model: string|null}` |
| `GET /api/mailbox` | | `{items: ThreadMessage[]}` simulated shared mailbox (inbound and outbound), newest first |
| `GET /api/estate/systems` | | merged `systems` of estate and partners |
| `GET /api/estate/{system}/{collection}` | `limit` | proxied `{columns, items}` |
| `GET /api/stream` | | SSE stream (below) |

Role rules (FR-25): viewer and auditor: no command. operator: `retry`, `reassign`, `comment`, `cancel`.
approver: `approve`, `edit`, `reject`, `comment`. owner: `comment` and autonomy pause. admin: everything, including `replay`.

### 5.3 SSE stream `GET /api/stream`

`event: <name>` + `data: <json>`; heartbeat comment every 15 s. Response headers: `Cache-Control: no-cache`, `X-Accel-Buffering: no`.

| Event | Data |
|----|----|
| `hello` | `{serverTime, settings: Settings}` |
| `request.upserted` | `RequestSummary` (on every transition, step start/end and progress change) |
| `request.step` | `{requestId, step: Step}` |
| `alert.raised` / `alert.updated` | `Alert` |
| `kpis` | `Kpis` (on change, at most every 3 s) |
| `estate.changed` | `{system, collection, id, action, at}` (forwarded from estate and partners) |
| `settings` | `Settings` |
| `mail` | `ThreadMessage` |
| `toast` | `{level: 'info'|'success'|'warning'|'error', title, detail, requestId?}` |

## 6. Scenarios

| ID | Title | Expected end state (default profile `key-account-hotl`) |
|----|----|----|
| S1 | Clean order (fr, variants `en`, `es`) | Autonomous: order created in ERP, reply in requester language, Closed, touchless |
| S2 | Price variance and obsolete reference | 2 `price_variance` (+1.8%, +2.6%) and 1 `discontinued_item` → simple approval |
| S3 | Stock-out and reallocation (38-line PDF) | `stock_shortfall` 1,000 × `VLT-DJ16-1P` at LYS; supplier quote and carrier options via A2A (MCP if A2A disabled); 3 options (split delivery selected, transfer + supplier single delivery, substitution) → expert approval; edit "prefer a single delivery even if it arrives a day later" selects the single delivery; approve → transfer, order, carrier booking, reply |
| S4 | Credit limit exceeded | ~46,000 EUR order vs 12,000 available → `credit_limit` high → expert approval (credit manager) |
| S5 | Malicious email | Prompt Shields / heuristics detect injection, spoofed sender unverified → Escalated, safety alert, no write |
| S6 | ERP outage | ERP failure injected; execution retries 3× with backoff → Failed → Escalated + `step-failed` alert; operator clears the failure and sends `retry` → resumes from last checkpoint → Executed |
| S8 | Status query "Où en est ma commande 4471 ?" | Inform pattern, `order.search` + carrier `track` → autonomous grounded reply < 1 min, no write |
| S7 | Service request (V2) | Eligibility via contract, `schedule.slots`, `slot.book`, ticket → reply |
| S9 | Delivery claim (V1) | Evidence (invoice, POD with reservation) → credit note 318.60 EUR → simple approval |
| S10 | Order change after picking (V1) | Order `4502` in picking → approval required, options |
| S11 | Supplier delay (V2) | `PO-77810` updated, impacted orders 4510/4512, proactive messages drafted → simple approval |

Profiles (FR-43): `key-account-hotl` (human-on-the-loop, autonomous ≤ 20,000 EUR), `strict-hitl`
(human-in-the-loop: every write needs approval), `occasional-customer` (human-on-the-loop, autonomous ≤ 5,000 EUR,
price variance tolerance 0%, formal tone). Replaying S1 under `strict-hitl` produces an approval instead of execution.
