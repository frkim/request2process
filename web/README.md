# Request2Process · Control Tower (web)

React 19 + Vite + TypeScript control tower for the Request2Process demonstrator. It consumes the control tower
API defined in [`docs/demo/contract.md`](../docs/demo/contract.md) section 5 (types copied verbatim in
`src/api/types.ts`) and the SSE stream `GET /api/stream`.

## Run locally

```powershell
npm ci                 # uses .npmrc → Microsoft protected npm feed
npm run dev            # http://localhost:5173, proxies /api → http://localhost:18000 (real API)
```

Without the back end, use the dependency-free mock (realistic data for every endpoint of contract 5.2, a simulated
workflow and a live SSE stream):

```powershell
npm run mock           # mock API on http://localhost:18100 (PORT env to change)
npm run dev:mock       # Vite proxying /api → http://localhost:18100 (see .env.mock)
```

Any other target: `$env:VITE_API_TARGET='http://host:port'; npm run dev`.

## Scripts

| Script | Purpose |
|----|----|
| `dev` / `dev:mock` | Vite dev server on port 5173 (SSE works through the proxy) |
| `build` | `tsc -b && vite build` → `dist/` |
| `lint` | ESLint (typescript-eslint, react-hooks, react-refresh) |
| `preview` | Serve `dist/` with the same `/api` proxy |
| `mock` | Start `mock/server.mjs` |

## Structure

- `src/api/` — `types.ts` (contract types), `client.ts` (fetch wrapper adding `X-Demo-User`, `X-Demo-Role`,
  `X-Correlation-Id`, problem-details errors), `endpoints.ts`, `stream.ts` (EventSource with backoff reconnect and
  snapshot resync), `queryClient.ts`.
- `src/store/` — `live.ts` (zustand store merged from SSE: requests, KPIs, alerts, settings, mailbox, estate changes,
  toasts, activity feed, flow particles), `ui.ts` (theme, language, density, motion, demo identity; localStorage).
- `src/pages/` — Overview, Requests, Request detail (`detail/*`), Approvals & exceptions, Agents, Systems, Mailbox,
  Assistant, Audit & config, Scenarios.
- `src/components/` — layout (top bar, nav rail, settings flyout), UI primitives, dialogs, process flow, JSON viewer.
- `src/i18n.ts` — English and French strings.

## Container

`Dockerfile` builds with `node:22-alpine` (`npm ci` through `.npmrc`) and serves `dist/` with `nginx:1.27-alpine`.
`nginx/default.conf.template` is rendered by the official image: SPA fallback, gzip, 1-year cache for hashed
`/assets/`, `no-cache` for `index.html`, `/healthz`, and `/api/` proxied to `${API_UPSTREAM}` (default
`http://r2p-api`) with buffering off and a 1-hour read timeout for SSE. The `Host` header is not overridden so Azure
Container Apps can route internal calls by app name.

```powershell
docker build -t r2p-web .
docker run -p 8080:80 -e API_UPSTREAM=http://host.docker.internal:18000 r2p-web
```
