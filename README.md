# Request2Process

Request2Process is an Order to Cash demonstrator. A request arrives in a simulated inbox with synthetic attachments. The app extracts the order, checks it against a mock ERP, proposes a resolution, and asks for approval when required. It then books the mock order and records a simulated reply. The stock-out scenario compares substitutions, reallocation between sites and split delivery.

The [functional specification](docs/Request2Process%20-%20Functional%20Specification.md), [technical architecture](docs/Request2Process%20-%20Technical%20Specification%20and%20Reference%20Architecture.md) and [implementation plan](docs/Request2Process%20-%20Implementation%20Plan%20for%20Agentic%20Development.md) describe a minimal, single-app design.

## Runnable demo

The runnable demo splits the control tower, workflow API, simulated estate and partner agents into four services on **Azure Container Apps**. The API uses a **Microsoft Entra ID** managed identity to call **Microsoft Foundry**. No database, real messaging channel or customer ERP is connected. Each stateful service keeps synthetic data in memory and reloads its fixtures on restart.

| Component | Folder | Role |
|----|----|----|
| Control tower | `web/` | React control tower: live overview and process flow, request queue, step timeline, lines, proposals, approvals, agents, simulated systems, mailbox, assistant, audit, scenario controls; settings flyout and light/dark/system theme |
| Workflow and API | `services/api/` | State machine, 16 agents, policy engine (profiles, thresholds, autonomy pause), idempotent execution, alerts, audit hash chain, Foundry calls (gpt-5-mini, Prompt Shields) with deterministic fallbacks |
| Simulated estate | `services/estate/` | SAP-style ERP, CRM, WMS and ITSM with capability endpoints and an MCP server |
| Partner agents | `services/partners/` | Supplier and carrier agents over A2A, with an MCP-style fallback route |
| Foundry hosted agents | `services/hosted-agents/` | Model-backed agents (intake, extraction, orchestrator, business assistant, communication) hosted by Foundry Agent Service; read-only, no business tools |
| Infrastructure | `infra/`, `scripts/` | Bicep for Azure Container Apps, Microsoft Foundry, ACR and monitoring; deployment and local run scripts |

Run scenarios S1 to S11 from the **Scenarios** page. The [integration contract](docs/demo/contract.md) lists their expected outcomes and the APIs shared by the services.

```powershell
scripts\run-local.ps1 -UseFoundry   # local: web http://localhost:5173, API 18000, estate 18001, partners 18002
scripts\run-local.ps1 -Stop
scripts\deploy.ps1                  # Azure: provision, build images with ACR Tasks, deploy container apps
```
