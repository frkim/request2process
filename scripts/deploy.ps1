<#
.SYNOPSIS
  Idempotent end-to-end deployment of the Request2Process demonstrator to Azure.

.DESCRIPTION
  1. Ensures the resource group exists.
  2. Deploys the platform (infra/main.bicep, deployApps=false): monitoring, ACR, identity, Foundry, ACA environment.
  3. Builds the container images with ACR Tasks (az acr build, no local Docker needed).
  4. Builds, registers and smoke-tests the Foundry hosted agents (scripts\deploy-hosted-agents.ps1).
  5. Deploys the four container apps (deployApps=true) with the image references.
  6. Prints the web URL and smoke-tests GET / and GET /api/health.

.EXAMPLE
  scripts\deploy.ps1                      # full deployment
  scripts\deploy.ps1 -SkipInfra -Only api,web   # rebuild and roll out api and web only
  scripts\deploy.ps1 -SkipBuild           # re-apply infra + apps with the latest images in ACR
#>
[CmdletBinding()]
param(
    [string]$ResourceGroup = 'rg-request2process-demo',
    [string]$Location = 'swedencentral',
    [string]$AcaLocation,  # region of the Container Apps environment if it must differ from -Location
    [string]$SubscriptionId = 'bb766161-890c-4a8e-9c63-981b510e4e38',
    [switch]$SkipInfra,
    [switch]$SkipBuild,
    [switch]$SkipApps,
    [switch]$SkipSmokeTest,
    [ValidateSet('web', 'api', 'estate', 'partners')]
    [string[]]$Only,
    [string]$Tag,
    [AllowEmptyString()]
    [ValidatePattern('^[A-Za-z0-9_-]*$')]
    [string]$FoundryAgentPrefix = 'r2p'
)

$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'  # avoids az acr build log streaming encoding errors on Windows

$repoRoot = Split-Path -Parent $PSScriptRoot
$template = Join-Path $repoRoot 'infra\main.bicep'
$parameters = Join-Path $repoRoot 'infra\main.parameters.json'
$outputsFile = Join-Path $repoRoot '.azure-outputs.json'

$services = [ordered]@{
    estate   = @{ Context = 'services\estate'; Param = 'estateImage'; App = 'r2p-estate' }
    partners = @{ Context = 'services\partners'; Param = 'partnersImage'; App = 'r2p-partners' }
    api      = @{ Context = 'services\api'; Param = 'apiImage'; App = 'r2p-api' }
    web      = @{ Context = 'web'; Param = 'webImage'; App = 'r2p-web' }
}

function Write-Step([string]$Message) { Write-Host "`n==> $Message" -ForegroundColor Cyan }

function Invoke-Az {
    $output = & az @args
    if ($LASTEXITCODE -ne 0) { throw "az $($args -join ' ') failed with exit code $LASTEXITCODE" }
    return $output
}

function Save-Outputs($deploymentOutputs) {
    $flat = [ordered]@{}
    foreach ($p in $deploymentOutputs.PSObject.Properties) { $flat[$p.Name] = $p.Value.value }
    $flat | ConvertTo-Json -Depth 5 | Set-Content -Path $outputsFile -Encoding utf8
    Write-Host "Deployment outputs saved to $outputsFile"
    return [pscustomobject]$flat
}

function Invoke-Deployment([string]$Name, [string[]]$ExtraParams) {
    $userParam = @(if ($principalIdUser) { "principalIdUser=$principalIdUser" })
    if ($AcaLocation) { $userParam += "acaLocation=$AcaLocation" }
    if ($FoundryAgentPrefix) { $userParam += "foundryAgentPrefix=$FoundryAgentPrefix" }
    $json = Invoke-Az deployment group create `
        --name $Name `
        --resource-group $ResourceGroup `
        --subscription $SubscriptionId `
        --template-file $template `
        --parameters $parameters `
        --parameters location=$Location @userParam @ExtraParams `
        --query properties.outputs -o json
    return Save-Outputs ($json | Out-String | ConvertFrom-Json)
}

# --- 0. Context -----------------------------------------------------------------------------------
Write-Step "Using subscription $SubscriptionId, resource group $ResourceGroup ($Location)"
Invoke-Az account show --subscription $SubscriptionId --query user.name -o tsv | Out-Null

$principalIdUser = ''
try {
    $principalIdUser = (& az ad signed-in-user show --query id -o tsv 2>$null)
    if ($LASTEXITCODE -ne 0) { $principalIdUser = '' }
} catch { $principalIdUser = '' }
if (-not $principalIdUser) { Write-Warning 'Signed-in principal is not a user; skipping local model access role assignments.' }

# --- 1. Resource group ----------------------------------------------------------------------------
Write-Step 'Ensuring resource group'
Invoke-Az group create --name $ResourceGroup --location $Location --subscription $SubscriptionId `
    --tags project=request2process env=demo --query properties.provisioningState -o tsv | Out-Null

# --- 2. Platform ----------------------------------------------------------------------------------
if ($SkipInfra) {
    Write-Step 'Skipping platform deployment (-SkipInfra); reading outputs of the last platform deployment'
    $json = Invoke-Az deployment group show --name r2p-platform --resource-group $ResourceGroup `
        --subscription $SubscriptionId --query properties.outputs -o json
    $outputs = Save-Outputs ($json | Out-String | ConvertFrom-Json)
} else {
    Write-Step 'Deploying platform (deployApps=false)'
    $outputs = Invoke-Deployment -Name 'r2p-platform' -ExtraParams @('deployApps=false')
}
$acrName = $outputs.acrName
$loginServer = $outputs.acrLoginServer
Write-Host "ACR: $loginServer | Foundry: $($outputs.foundryAccountName) | ACA env: $($outputs.acaEnvironmentName)"

if ($FoundryAgentPrefix -and -not $SkipApps) {
    $accountType = Invoke-Az account show --subscription $SubscriptionId --query user.type -o tsv
    if ($accountType -eq 'servicePrincipal') {
        $appId = Invoke-Az account show --subscription $SubscriptionId --query user.name -o tsv
        $deployerId = Invoke-Az ad sp show --id $appId --query id -o tsv
        if (-not $deployerId) { throw 'Could not determine the deployment service principal object id.' }
        $projectId = "/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup/providers/Microsoft.CognitiveServices/accounts/$($outputs.foundryAccountName)/projects/$($outputs.foundryProjectName)"
        $projectManagerRole = 'eadc314b-1a2d-4efa-be10-5d325db5065e'
        $assignment = Invoke-Az role assignment list --subscription $SubscriptionId --assignee-object-id $deployerId `
            --scope $projectId --include-inherited --role $projectManagerRole --query '[0].id' -o tsv
        if (-not $assignment) {
            Write-Step 'Granting the deployment service principal Foundry Project Manager on the project'
            Invoke-Az role assignment create --subscription $SubscriptionId --assignee-object-id $deployerId `
                --assignee-principal-type ServicePrincipal --role $projectManagerRole --scope $projectId -o none | Out-Null
        }
    }
}

# --- 3. Images ------------------------------------------------------------------------------------
if (-not $Tag) {
    $sha = (& git -C $repoRoot rev-parse --short HEAD 2>$null)
    $stamp = Get-Date -Format 'yyyyMMddHHmmss'
    $Tag = if ($LASTEXITCODE -eq 0 -and $sha) { "$sha-$stamp" } else { $stamp }
}
$selected = if ($Only) { $Only } else { @($services.Keys) }
$images = @{}

if (-not $SkipBuild) {
    foreach ($name in $selected) {
        $svc = $services[$name]
        $context = Join-Path $repoRoot $svc.Context
        if (-not (Test-Path (Join-Path $context 'Dockerfile'))) {
            throw "Cannot build '$name': $($svc.Context)\Dockerfile not found."
        }
        if (-not (Test-Path (Join-Path $context '.dockerignore'))) {
            Write-Warning "$($svc.Context) has no .dockerignore; local folders such as .venv or node_modules will be uploaded."
        }
        Write-Step "Building $name -> $loginServer/${name}:$Tag (ACR Tasks)"
        # Queue without streaming logs (the CLI log streamer crashes on non-ASCII output on Windows), then poll.
        $runId = & az acr build --registry $acrName --subscription $SubscriptionId --image "${name}:$Tag" --no-logs `
            --query runId -o tsv $context
        if ($LASTEXITCODE -ne 0 -or -not $runId) { throw "az acr build failed to queue for '$name' (exit code $LASTEXITCODE)" }
        $status = 'Queued'
        $deadline = (Get-Date).AddMinutes(20)
        while ($status -in 'Queued', 'Started', 'Running' -and (Get-Date) -lt $deadline) {
            Start-Sleep -Seconds 10
            $status = & az acr task show-run --registry $acrName --subscription $SubscriptionId --run-id $runId --query status -o tsv
        }
        Write-Host "  run $runId -> $status"
        if ($status -ne 'Succeeded') {
            Write-Host "  inspect with: az acr task logs --registry $acrName --run-id $runId"
            throw "ACR build for '$name' ended with status '$status'"
        }
        $images[$name] = "$loginServer/${name}:$Tag"
    }
}

# --- 4. Container apps ----------------------------------------------------------------------------
if ($SkipApps) {
    Write-Step 'Skipping container apps (-SkipApps)'
    return
}

Write-Step 'Resolving image references'
foreach ($name in $services.Keys) {
    if ($images.ContainsKey($name)) { continue }
    $svc = $services[$name]
    $current = (& az containerapp show --name $svc.App --resource-group $ResourceGroup --subscription $SubscriptionId `
            --query 'properties.template.containers[0].image' -o tsv 2>$null)
    if ($LASTEXITCODE -eq 0 -and $current) { $images[$name] = $current; continue }
    $latest = (& az acr repository show-tags --name $acrName --subscription $SubscriptionId --repository $name `
            --orderby time_desc --top 1 -o tsv 2>$null)
    if ($LASTEXITCODE -eq 0 -and $latest) { $images[$name] = "$loginServer/${name}:$latest" }
}
foreach ($name in $services.Keys) { Write-Host ("  {0,-9} {1}" -f $name, $(if ($images.ContainsKey($name)) { $images[$name] } else { '<missing>' })) }

$missing = @($services.Keys | Where-Object { -not $images.ContainsKey($_) })
if ($missing.Count -gt 0) {
    throw "No image available for: $($missing -join ', '). Container apps are not deployed; build them first."
}

if ($FoundryAgentPrefix) {
    Write-Step "Preparing Foundry hosted agents $FoundryAgentPrefix-*"
    $hostedParams = @{
        ResourceGroup = $ResourceGroup
        SubscriptionId = $SubscriptionId
        AgentPrefix = $FoundryAgentPrefix
    }
    if ($SkipBuild -or $Only) { $hostedParams.VerifyOnly = $true }
    & (Join-Path $PSScriptRoot 'deploy-hosted-agents.ps1') @hostedParams -AutoVersion
}

Write-Step 'Deploying container apps (deployApps=true)'
$appParams = @('deployApps=true')
foreach ($name in $services.Keys) { $appParams += "$($services[$name].Param)=$($images[$name])" }
$outputs = Invoke-Deployment -Name 'r2p-apps' -ExtraParams $appParams

$webUrl = $outputs.webUrl
Write-Host "`nWeb URL: $webUrl" -ForegroundColor Green

# --- 5. Smoke test --------------------------------------------------------------------------------
if ($SkipSmokeTest) { return }
if (-not $webUrl) { throw 'Deployment did not return a web URL for the smoke test.' }

function Test-Endpoint([string]$Url, [int]$TimeoutSeconds = 300) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $r = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 20
            if ($r.StatusCode -eq 200) {
                $body = $r.Content
                if ($body.Length -gt 120) { $body = $body.Substring(0, 120) + '...' }
                Write-Host "  OK   $Url -> 200 $body" -ForegroundColor Green
                return $true
            }
        } catch { Start-Sleep -Seconds 10 }
    }
    Write-Host "  FAIL $Url (no HTTP 200 within $TimeoutSeconds s)" -ForegroundColor Red
    return $false
}

Write-Step 'Smoke testing'
$ok = (Test-Endpoint "$webUrl/") -and (Test-Endpoint "$webUrl/api/health")
if (-not $ok) {
    Write-Warning "Smoke test failed. Check logs: az containerapp logs show -n r2p-api -g $ResourceGroup --subscription $SubscriptionId --tail 100"
    exit 1
}
Write-Host "`nDeployment complete: $webUrl" -ForegroundColor Green
