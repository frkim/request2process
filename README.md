# Request2Process

Request2Process is an accelerator that turns the handling of an incoming request (order, replenishment request, service request, complaint) into an end-to-end agentic flow. The request arrives by email, attachment, Teams or portal; a team of specialised agents understands it, checks it, builds a processing proposal, has it validated by a human when needed, then executes it in the customer's system of record (ERP, CRM, ITSM) and replies to the requester.

The core of the IP is the Order to Cash scenario, already in production or being deployed at several customers. The IP generalises this core into a reusable Request2Process model for other industries and includes, as an extension, stock-out management: when a request cannot be fulfilled, a workflow proposes scenarios (substitution, reallocation between warehouses, split delivery) for a human to decide on.

## Demonstrator

This repository contains a working MVP demonstrator of the specifications in `docs/`. Every third-party system is simulated with synthetic in-memory data; models run in Microsoft Foundry.

| Component | Folder | Role |
|----|----|----|
| Control tower | `web/` | React control tower: live overview and process flow, request queue, step timeline, lines, proposals, approvals, agents, simulated systems, mailbox, assistant, audit, scenario controls; settings flyout and light/dark/system theme |
| Workflow and API | `services/api/` | State machine, 16 agents, policy engine (profiles, thresholds, autonomy pause), idempotent execution, alerts, audit hash chain, Foundry calls (gpt-4o-mini, gpt-5-mini, Prompt Shields) with deterministic fallbacks |
| Simulated estate | `services/estate/` | SAP-style ERP, CRM, WMS and ITSM with capability endpoints and an MCP server |
| Partner agents | `services/partners/` | Supplier and carrier agents over A2A, with an MCP-style fallback route |
| Infrastructure | `infra/`, `scripts/` | Bicep for Azure Container Apps, Microsoft Foundry, ACR and monitoring; deployment and local run scripts |

Scenarios S1 to S11 of the functional specification can be run from the **Scenarios** page. The integration contract between components is in `docs/demo/contract.md`.

```powershell
scripts\run-local.ps1 -UseFoundry   # local: web http://localhost:5173, API 18000, estate 18001, partners 18002
scripts\run-local.ps1 -Stop
scripts\deploy.ps1                  # Azure: provision, build images with ACR Tasks, deploy container apps
```
