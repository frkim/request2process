# Request2Process demonstrator — Azure infrastructure

Bicep templates (resource-group scope) for the demonstrator described in `docs/demo/contract.md`.

## What is deployed

| Resource | Name (suffix = `take(uniqueString(rg.id), 8)`) | Notes |
|----|----|----|
| Log Analytics workspace | `log-r2p-<suffix>` | 30-day retention, receives ACA logs |
| Application Insights | `appi-r2p-<suffix>` | Workspace-based; connection string injected as a container app secret |
| Container registry | `crr2p<suffix>` | Basic, admin user **disabled**; images built with ACR Tasks |
| User-assigned identity | `id-r2p-<suffix>` | AcrPull on the ACR; Cognitive Services OpenAI User, Cognitive Services User and Azure AI User (Foundry User) on Foundry |
| Microsoft Foundry account | `aif-r2p-<suffix>` | `AIServices`, S0, `disableLocalAuth: true` (Entra ID only), project management enabled |
| Foundry project | `proj-request2process` | Display name "Request2Process" |
| Model deployments | `gpt-5-mini` (2025-08-07, DataZoneStandard, 50K TPM) | Default for all `MODEL_*` tiers |
| Container Apps environment | `cae-r2p-<suffix>` | Consumption workload profile, in `acaLocation` (**francecentral**) |
| Container apps (only when `deployApps=true`) | `r2p-web` (external, 80), `r2p-api` (internal, 8000), `r2p-estate` (internal, 8001), `r2p-partners` (internal, 8002) | 1 replica each (in-memory state), UAMI for ACR pull and Foundry, `/health` probes (`/` for web) |

The deploying user (`principalIdUser`) receives the same three Foundry roles so that the API can call the
models locally with `az login` credentials (`DefaultAzureCredential`). No keys or passwords are used anywhere.

Internal apps set `allowInsecure: true` so that apps call each other over plain HTTP inside the environment
(`http://r2p-api`, `http://r2p-estate`, `http://r2p-partners`); only `r2p-web` is reachable from the internet.

### Model migration and Foundry agents

The default is `gpt-5-mini`: it is newer than `gpt-4o-mini`, is already deployed by this template in
Sweden Central using Data Zone Standard, and supports this app's chat and JSON workloads. It is not the newest
model family: [Microsoft Q&A](https://learn.microsoft.com/en-us/answers/questions/5949072/clarification-needed-gpt-data-zone-standard-deploy)
reports that `gpt-5.4-mini` Data Zone Standard is not available in Sweden Central. Verify current regional
availability and subscription quota before choosing a newer model; Global Standard changes the processing
boundary. All tiers now share its 50K TPM allocation. GPT-5 mini can have different latency, output and
token costs, so exercise the demo scenarios with Foundry enabled before switching a live demo.
Microsoft lists April 14, 2027 as the retirement date for
`gpt-4o-mini` 2024-07-18 in active Azure public cloud offers; see the
[retirement schedule](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirement-schedule).

Redeploy the platform and API with `scripts\deploy.ps1` to apply the defaults. The old model is no longer
provisioned by this template, but an incremental deployment does **not** delete an existing `gpt-4o-mini`
deployment. Keep it for rollback until the new model is validated, then remove it manually in Foundry if
desired. To roll back a hosted app, deploy `main.bicep` with `modelSmall` and `modelStandard` set to an
existing compatible deployment. For a directly launched local API, set `MODEL_SMALL` and `MODEL_STANDARD`;
`run-local.ps1 -UseFoundry` instead sets its own model names.

### Hosted intake classifier

The optional `r2p-intake` hosted agent implements the read-only classification step in
`services/hosted-intake`. Other agents, screening, validation, policy, approvals and all writes remain in
the API. The agent calls the project model using its own Foundry-managed identity and has no transactional
tools. API calls are stateless (`store=false`), propagate the correlation ID, and validate the returned
classification in the API. A failed hosted call is logged and shown in the step's tool calls; keyword rules
still apply. Telemetry message-content capture is disabled in the agent image.

Deploying creates billable Foundry hosted-agent compute and an ACR image. Prerequisites: deploy the platform,
sign in with Azure CLI, have Foundry Project Manager permissions, permission to build images and create
registry role assignments, and sufficient hosted-agent and model quota. The script grants the Foundry
project's system-assigned identity AcrPull on the demo registry for image pulls. Foundry creates the agent
identity; verify that it can invoke the project model. See
[hosted-agent deployment](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/deploy-hosted-agent)
and [regional limits](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/limits-quotas-regions).

```powershell
scripts\deploy-hosted-intake.ps1
# For an existing r2p-intake agent, create a new version instead:
scripts\deploy-hosted-intake.ps1 -NewVersion
```

The script builds the image, registers the agent and waits for the version to become active. A new version
can receive traffic immediately if the endpoint follows latest; check any pinned endpoint routing in Foundry.
Before enabling it, invoke the endpoint as an authorized user with a synthetic request:

```powershell
$o = Get-Content .azure-outputs.json -Raw | ConvertFrom-Json
$token = az account get-access-token --resource https://ai.azure.com --query accessToken -o tsv
$inputJson = @{ subject = 'Order'; body = 'Please deliver 10 items'; correlationId = 'smoke-1' } | ConvertTo-Json -Compress
$body = @{ input = $inputJson; store = $false } | ConvertTo-Json -Compress
$result = Invoke-RestMethod -Method Post -Uri "$($o.foundryProjectEndpoint)/agents/r2p-intake/endpoint/protocols/openai/responses?api-version=v1" `
    -Headers @{ Authorization = "Bearer $token"; 'X-Correlation-Id' = 'smoke-1' } -ContentType 'application/json' -Body $body
$result.output | ConvertTo-Json -Depth 10
```

Confirm the output contains a classification and the intended model. Then build and deploy the API with
`scripts\deploy.ps1 -FoundryIntakeAgent r2p-intake` and run the demo scenarios with Foundry enabled. Repeat
the parameter on subsequent deployments; omit it to roll back to the in-process model call. The hosted agent
is not deployed or enabled by the ordinary platform deployment. The API identity needs Foundry agent
invocation permissions at the project; verify RBAC if the call returns 403. Cold starts, the shared model
quota and hosted-agent compute can affect latency and costs.

### Files

- `main.bicep`: orchestration, names, tags (`project=request2process`, `env=demo`), outputs.
- `modules/monitoring.bicep`, `modules/registry.bicep` (ACR + identity + AcrPull), `modules/foundry.bicep`,
  `modules/aca-environment.bicep`, `modules/container-app.bicep` (generic app).
- `main.parameters.json`: default parameters (`location=swedencentral`, `acaLocation=francecentral`, `deployApps=false`).

> Region note: in December 2026 `swedencentral` rejected new Container Apps environments
> (`ManagedEnvironmentCapacityHeavyUsageError`), so the environment and apps run in `francecentral` while
> Foundry, ACR and monitoring stay in `swedencentral` (model quota). Changing `acaLocation` later requires
> deleting the environment first (a resource cannot change region).

### Key parameters

| Parameter | Default | Purpose |
|----|----|----|
| `location` | resource group location | Region of every resource (Foundry quota was verified in `swedencentral`) |
| `acaLocation` | `location` | Region of the Container Apps environment and apps, if ACA capacity is constrained in `location` |
| `principalIdUser` | empty | Object id of a user given model access for local testing |
| `deployApps` | `false` | `false` = platform only; `true` = also the four container apps |
| `foundryIntakeAgent` | empty | Hosted intake agent name; empty keeps in-process classification |
| `webImage`, `apiImage`, `estateImage`, `partnersImage` | empty | Full image references `<acr>.azurecr.io/<name>:<tag>` (required when `deployApps=true`) |

## Deploy

Prerequisites: Azure CLI logged in (`az login`), Bicep (`az bicep install`). Docker is **not** needed.

```powershell
# Full deployment: platform, image builds (ACR Tasks), container apps, smoke test
scripts\deploy.ps1

# Rebuild and roll out a subset (other apps keep their current image)
scripts\deploy.ps1 -SkipInfra -Only api,web

# Platform only (what was provisioned before the application code existed)
scripts\deploy.ps1 -SkipBuild -SkipApps
```

`deploy.ps1` is idempotent: it ensures the resource group, deploys `main.bicep` with `deployApps=false`
(deployment `r2p-platform`), builds `services/estate`, `services/partners`, `services/api` and `web` with
`az acr build` (tag `<git sha>-<timestamp>`; a missing Dockerfile fails the deployment), then
deploys `main.bicep` again with `deployApps=true` and the image references (deployment `r2p-apps`), prints
`https://<web fqdn>` and smoke-tests `GET /` and `GET /api/health`. Outputs (no secrets) are written to
`.azure-outputs.json` at the repository root; `scripts\run-local.ps1 -UseFoundry` reads them.

### GitHub Actions

The [build and deploy workflow](../.github/workflows/deploy.yml) runs on pushes to `main` and can also
be started manually from the Actions tab. It builds all four images with ACR Tasks, deploys the platform
and apps, and runs the script's smoke tests. Deployments use process-local state, which is lost on restart.

Configure the repository secret `AZURE_CREDENTIALS` as the JSON credentials of an Azure service principal,
with `clientId`, `clientSecret`, `subscriptionId`, and `tenantId`. The workflow uses that subscription,
not the local script's default subscription. The principal needs permission to create or update the
resource group and its resources, run ACR Tasks, and create role assignments (including AcrPull and
Foundry roles); resource group creation requires subscription-scope permission. Register the required
Azure resource providers and ensure the subscription has sufficient regional quota.

Optional repository variables `AZURE_RESOURCE_GROUP`, `AZURE_LOCATION`, and `AZURE_ACA_LOCATION`
override the defaults `rg-request2process-demo`, `swedencentral`, and `francecentral`, respectively.
Changing an existing Container Apps environment's region requires recreating it.

Manual equivalent of the platform step:

```powershell
az deployment group create -g rg-request2process-demo -n r2p-platform `
  -f infra\main.bicep -p infra\main.parameters.json `
  -p principalIdUser=$(az ad signed-in-user show --query id -o tsv)
```

## Cost notes (indicative, demo usage)

- Container Apps: 4 always-on replicas (min = max = 1), 2.5 vCPU / 5 GiB in total on the Consumption plan —
  the main running cost (roughly a few EUR per day). Scale-to-zero is not used because state is in memory.
- Foundry models: pay per token (DataZoneStandard); idle deployments cost nothing.
- ACR Basic: small fixed daily cost. Log Analytics / Application Insights: pay per GB ingested (low for a demo).

Tear the environment down when the demo is over.

## Tear down

```powershell
az group delete --name rg-request2process-demo --subscription bb766161-890c-4a8e-9c63-981b510e4e38 --yes --no-wait
```

The Foundry account is soft-deleted; to reuse the same name within 48 hours, purge it:
`az cognitiveservices account purge --name aif-r2p-<suffix> --resource-group rg-request2process-demo --location swedencentral`.
