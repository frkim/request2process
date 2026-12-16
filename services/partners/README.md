# Partner agents (`services/partners`, port 8002)

Simulated external partners of the Request2Process demonstrator, held in memory and regenerated
deterministically (seed `20261216`, "today" = real date at start or reset, D+n = business days):

- **Supplier agent "Voltis Industrie" (`S-500`)**: skills `quote`, `confirm_po`.
- **Carrier agent "TransAlp Logistique"**: skills `delivery_options`, `book`, `track`, `proof_of_delivery`.

Each agent is reachable over **A2A** (agent card + JSON-RPC 2.0) and through an equivalent **MCP-style**
capability route. Both routes run the same code path and return identical `data` for the same input.
See `docs/demo/contract.md` section 3 for the binding contract.

## Run

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt      # uses the protected feed from pip.ini
.venv\Scripts\python -m pytest
.venv\Scripts\uvicorn app.main:app --port 8002 --reload
```

Container: `docker build -t r2p-partners .` then `docker run -p 8002:8002 r2p-partners`.

## Endpoints

| Route | Purpose |
|----|----|
| `GET /health` | `{"status":"ok","service":"partners","version":"1.0.0"}` |
| `GET /supplier/.well-known/agent-card.json`, `GET /carrier/.well-known/agent-card.json` | A2A agent cards (protocol 0.3.0, `url` derived from the request base URL) |
| `POST /supplier/a2a`, `POST /carrier/a2a` | JSON-RPC 2.0: `message/send` (DataPart `{skill, ...arguments}`), `tasks/get` (`{id}` = request or response messageId) |
| `POST /capabilities/{capability}` | `supplier.quote`, `supplier.confirm_po`, `carrier.options`, `carrier.book`, `carrier.track`, `carrier.pod` in the estate envelope |
| `GET /systems`, `GET /systems/{system}/{collection}?limit=200` | Screens: `supplier` (`quotes`, `confirmations`), `carrier` (`bookings`, `shipments`), newest first |
| `GET /events` | SSE `estate.changed` `{system, collection, id, action, at}`, `: ping` every 15 s |
| `POST /admin/reset`, `POST /admin/latency {ms}`, `POST /admin/failure {system, enabled}`, `GET /admin/state` | Scenario controls (reset also clears latency and failures) |

Example A2A call:

```powershell
$body = '{"jsonrpc":"2.0","id":"1","method":"message/send","params":{"message":{"role":"user","messageId":"m-1","parts":[{"kind":"data","data":{"skill":"quote","sku":"VLT-DJ16-1P","quantity":500,"deliverTo":"LYS"}}]}}}'
curl.exe -s -X POST http://localhost:8002/supplier/a2a -H "Content-Type: application/json" -d $body
```

### Error mapping

| Situation | A2A (JSON-RPC) | MCP-style route |
|----|----|----|
| Unknown method | `-32601` | n/a |
| Malformed JSON / request | `-32700` / `-32600` | HTTP 200 `ok:false`, `invalid` |
| Invalid arguments or unknown skill | `-32602`, `data.code = "invalid"` | HTTP 200 `ok:false`, `invalid` |
| Business error (`not_found`, `conflict`, ...) | `-32000`, `data.code` = business code | HTTP 200 `ok:false`, same code |
| Injected failure | HTTP 503, `-32000`, `data.code = "unavailable"` | HTTP 503 `ok:false`, `unavailable` |
| Unknown task (`tasks/get`) | `-32001` | n/a |

The bearer security scheme in the cards is descriptive only; it is not enforced in the demonstrator.

## Seeded behaviour (contract section 4)

- `quote` `VLT-DJ16-1P`: unit price 7.90 EUR, delivery D+2 for quantity ≤ 500, D+4 above. Other catalogue SKUs use a
  fixed price list; unknown SKUs get a deterministic price (5–200 EUR) and lead time (2–6 days). Quote ids
  `Q-…` are deterministic per day from (sku, quantity, deliverTo); validity D+10.
- `confirm_po` `PO-77810`: 2,000 × `VLT-ID40-30`, original date D+3, confirmed D+9 (slip of 6 business days),
  status `delayed`. `PO-77795`, `PO-77802`, `PO-77815` confirm on time; other POs → `not_found`.
- `delivery_options`: `single` = one shipment on max(readyDates) + 1 business day costing 145 + 0.12 × kg;
  `split` (when `splitAllowed` and more than one distinct ready date) = one shipment per ready date + 1 business
  day costing 95 + 0.12 × kg of its share (weight spread evenly). `deliveryDate` is the last shipment date.
  Option ids `OPT-…` are deterministic from the inputs.
- `book`: `BK-…` booking with one `TA-…` tracking number per shipment, idempotent on `clientReference`
  (falls back to `requestId`, or the `Idempotency-Key` header on the MCP route); booked shipments are trackable.
- `track`: order `4471` → `TA-88213457`, `in_transit`, ETA D+1, five events (Gonesse hub → Lyon Corbas hub);
  30 historical shipments for orders 4300–4599.
- `proof_of_delivery`: order `4390` → delivered D-3, signed by "M. Garcia", reservation
  "2 couronnes de câble endommagées (emballage écrasé)"; other delivered orders have no reservation.

Results may carry a few additive fields beyond the contract (`currency`, `carrier`, `sku`, `originalDate`,
`delayDays`, `reason`, `trackingNumber` on POD). Inbound content is validated with pydantic and treated as data.
Telemetry is enabled only when `APPLICATIONINSIGHTS_CONNECTION_STRING` is set.
