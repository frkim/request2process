<#
.SYNOPSIS
  Build, register and verify the Request2Process model-backed agents with Foundry Agent Service.
.DESCRIPTION
  One image (services/hosted-agents) serves every role; each role is registered as its own hosted agent
  named <AgentPrefix>-<role>, routed to its new version only after it is active, then smoke-tested.
  A failed smoke test restores that agent's previous endpoint version selector.
.EXAMPLE
  scripts\deploy-hosted-agents.ps1 -AutoVersion
  scripts\deploy-hosted-agents.ps1 -VerifyOnly
  scripts\deploy-hosted-agents.ps1 -Roles intake,communication -NewVersion
#>
[CmdletBinding()]
param(
    [string]$ResourceGroup = 'rg-request2process-demo',
    [string]$SubscriptionId = 'bb766161-890c-4a8e-9c63-981b510e4e38',
    [ValidatePattern('^[A-Za-z0-9_-]+$')]
    [string]$AgentPrefix = 'r2p',
    [ValidateSet('intake', 'extraction', 'orchestrator', 'assistant', 'communication')]
    [string[]]$Roles = @('intake', 'extraction', 'orchestrator', 'assistant', 'communication'),
    [string]$Model = 'gpt-5-mini',
    [string]$ReasoningModel,
    [switch]$NewVersion,
    [switch]$AutoVersion,
    [switch]$VerifyOnly
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$outputsFile = Join-Path $repoRoot '.azure-outputs.json'
if (-not (Test-Path $outputsFile)) { throw 'Deploy the platform first; .azure-outputs.json is missing.' }
$o = Get-Content $outputsFile -Raw | ConvertFrom-Json
$endpoint = $o.foundryProjectEndpoint.TrimEnd('/')
if (-not $ReasoningModel) { $ReasoningModel = $Model }

$requestTypes = @('sales-order', 'order-change', 'order-status-query', 'claim', 'supplier-confirmation', 'service-request', 'off-topic')
$smokeTests = @{
    intake        = @{ Task = 'classify'; Input = @{ subject = 'Order'; body = 'Please deliver 10 items' }
        Check = { param($out) $out -is [pscustomobject] -and $out.requestType -in $requestTypes -and $out.language -in @('fr', 'en', 'es') -and
            $out.confidence -is [ValueType] -and $out.confidence -isnot [bool] -and $out.confidence -ge 0 -and $out.confidence -le 1 } }
    extraction    = @{ Task = 'extract'; Input = @{ body = 'Please deliver 10 x CAB-100 cable reels.'; attachments = '' }
        Check = { param($out) $out -is [pscustomobject] -and $out.lines -is [array] } }
    orchestrator  = @{ Task = 'justify'; Input = @{ facts = @{ selected = @{ label = 'Ship from the main warehouse' }; alternatives = @(); findings = @() } }
        Check = { param($out) $out -is [string] -and $out.Trim() } }
    assistant     = @{ Task = 'map-edit'; Input = @{ options = @(@{ optionId = 'opt-a'; label = 'Ship from the main warehouse' }); instruction = 'Use the main warehouse' }
        Check = { param($out) $out -is [pscustomobject] -and ($null -eq $out.optionId -or $out.optionId -eq 'opt-a') } }
    communication = @{ Task = 'polish'; Input = @{ body = 'Hello, your order 12345 ships on 2026-12-20. Regards'; language = 'en'; tone = 'professional' }
        Check = { param($out) $out -is [string] -and $out.Trim() } }
}

function Invoke-Az {
    $result = & az @args
    if ($LASTEXITCODE -ne 0) { throw "Azure CLI failed with exit code $LASTEXITCODE." }
    return $result
}

function Invoke-AzRestBody([string]$Method, [string]$Url, $Body, [string[]]$Extra = @()) {
    $bodyFile = [IO.Path]::GetTempFileName()
    try {
        [IO.File]::WriteAllText($bodyFile, ($Body | ConvertTo-Json -Depth 20), [Text.UTF8Encoding]::new($false))
        return Invoke-Az rest --subscription $SubscriptionId --method $Method --url $Url --resource 'https://ai.azure.com' `
            @Extra --body "@$bodyFile" -o json
    } finally {
        Remove-Item -LiteralPath $bodyFile -Force
    }
}

function Set-AgentRouting([string]$AgentUrl, $Selector) {
    $routing = @{ agent_endpoint = @{ version_selector = $Selector; protocol_configuration = @{ responses = @{} } } }
    Invoke-AzRestBody patch $AgentUrl $routing @('--headers', 'Content-Type=application/merge-patch+json') | Out-Null
}

function Get-Agent([string]$AgentUrl) {
    for ($attempt = 0; $attempt -lt 12; $attempt++) {
        try {
            return Invoke-RestMethod -Method Get -Uri $AgentUrl -Headers $headers
        } catch {
            $status = $_.Exception.Response.StatusCode
            if ($status -eq 404) { return $null }
            if ($status -ne 403 -or $attempt -eq 11) { throw }
            Start-Sleep -Seconds 10
        }
    }
}

function Test-Agent([string]$AgentName, [string]$Role) {
    $smoke = $smokeTests[$Role]
    $correlationId = "deploy-$([guid]::NewGuid().ToString('N'))"
    $inputJson = @{ task = $smoke.Task; correlationId = $correlationId; input = $smoke.Input } | ConvertTo-Json -Compress -Depth 10
    $smokeBody = @{ input = $inputJson; store = $false } | ConvertTo-Json -Compress
    $smokeHeaders = @{ Authorization = "Bearer $token"; 'X-Correlation-Id' = $correlationId }
    $smokeUrl = "$endpoint/agents/$AgentName/endpoint/protocols/openai/responses?api-version=v1"
    $lastError = $null
    for ($attempt = 0; $attempt -lt 12; $attempt++) {
        try {
            $result = Invoke-RestMethod -Method Post -Uri $smokeUrl -Headers $smokeHeaders `
                -ContentType 'application/json' -Body $smokeBody -TimeoutSec 90
            $texts = @($result.output | Where-Object { $_.type -eq 'message' } |
                ForEach-Object { $_.content } | Where-Object { $_.type -eq 'output_text' })
            if ($texts.Count -ne 1) { throw 'Expected exactly one output text.' }
            $envelope = $texts[0].text | ConvertFrom-Json
            if ($envelope.task -ne $smoke.Task -or $envelope.model -ne $Model -or
                $envelope.tokensIn -isnot [long] -or $envelope.tokensIn -lt 0 -or
                $envelope.tokensOut -isnot [long] -or $envelope.tokensOut -lt 0 -or
                -not (& $smoke.Check $envelope.output)) {
                throw "Hosted agent returned an invalid $($smoke.Task) output, model or usage."
            }
            Write-Host "Hosted agent $AgentName passed the $($smoke.Task) smoke test."
            return
        } catch {
            $lastError = $_
            if ($attempt -lt 11) { Start-Sleep -Seconds 10 }
        }
    }
    throw "Hosted agent '$AgentName' failed the $($smoke.Task) smoke test: $lastError"
}

$token = Invoke-Az account get-access-token --subscription $SubscriptionId --resource 'https://ai.azure.com' --query accessToken -o tsv
if (-not $token) { throw 'Could not obtain a Foundry access token.' }
$headers = @{ Authorization = "Bearer $token" }

$existing = @{}
foreach ($role in $Roles) {
    $name = "$AgentPrefix-$role"
    $existing[$role] = Get-Agent "$endpoint/agents/$($name)?api-version=v1"
    if ($VerifyOnly -and -not $existing[$role]) { throw "Hosted agent '$name' does not exist. Run a full deployment first." }
}

if (-not $VerifyOnly) {
    $projectId = "/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup/providers/Microsoft.CognitiveServices/accounts/$($o.foundryAccountName)/projects/$($o.foundryProjectName)"
    $accountId = "/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup/providers/Microsoft.CognitiveServices/accounts/$($o.foundryAccountName)"
    $registryId = Invoke-Az acr show --name $o.acrName --subscription $SubscriptionId --query id -o tsv
    $principalId = Invoke-Az resource show --ids $projectId --api-version 2025-06-01 --query identity.principalId -o tsv
    if (-not $principalId) { throw 'Foundry project system-assigned identity is missing.' }
    $role = Invoke-Az role assignment list --subscription $SubscriptionId --assignee-object-id $principalId --scope $registryId `
        --role AcrPull --query '[0].id' -o tsv
    if (-not $role) {
        Invoke-Az role assignment create --assignee-object-id $principalId --assignee-principal-type ServicePrincipal `
            --subscription $SubscriptionId --role AcrPull --scope $registryId -o none | Out-Null
    }

    $tag = "agents-$(Get-Date -Format 'yyyyMMddHHmmss')"
    $image = "$($o.acrLoginServer)/hosted-agents:$tag"
    Invoke-Az acr build --registry $o.acrName --subscription $SubscriptionId --image "hosted-agents:$tag" `
        (Join-Path $repoRoot 'services\hosted-agents') | Out-Host
}

foreach ($role in $Roles) {
    $name = "$AgentPrefix-$role"
    $agentUrl = "$endpoint/agents/$($name)?api-version=v1"
    $existingAgent = $existing[$role]
    if (-not $VerifyOnly) {
        $environment = @{ AZURE_AI_MODEL_DEPLOYMENT_NAME = $Model; R2P_AGENT_ROLE = $role; PYTHONNOUSERSITE = '1' }
        if ($role -eq 'orchestrator') { $environment.AZURE_AI_REASONING_MODEL_DEPLOYMENT_NAME = $ReasoningModel }
        $definition = @{
            kind = 'hosted'
            container_configuration = @{ image = $image }
            cpu = '1'
            memory = '2Gi'
            protocol_versions = @(@{ protocol = 'responses'; version = '2.0.0' })
            environment_variables = $environment
        }
        $createVersion = $NewVersion -or ($AutoVersion -and $existingAgent)
        $body = if ($createVersion) { @{ definition = $definition } } else { @{ name = $name; definition = $definition } }
        $url = if ($createVersion) { "$endpoint/agents/$name/versions?api-version=v1" } else { "$endpoint/agents?api-version=v1" }
        $createdAgent = Invoke-AzRestBody post $url $body | Out-String | ConvertFrom-Json
        $version = if ($createVersion) { $createdAgent.version } else { $createdAgent.versions.latest.version }
        if (-not $version) { throw "Foundry did not return a version for '$name'; inspect the agent before retrying." }

        $agentPrincipalId = ''
        for ($attempt = 0; $attempt -lt 12 -and -not $agentPrincipalId; $attempt++) {
            $agentDetails = Invoke-RestMethod -Method Get -Uri $agentUrl -Headers $headers
            $agentPrincipalId = $agentDetails.instance_identity.principal_id
            if (-not $agentPrincipalId) { Start-Sleep -Seconds 5 }
        }
        if (-not $agentPrincipalId) { throw "Hosted agent '$name' has no instance identity." }
        foreach ($roleName in @('53ca6127-db72-4b80-b1b0-d745d6d5456d', 'Cognitive Services OpenAI User')) {
            $assignment = Invoke-Az role assignment list --subscription $SubscriptionId --assignee-object-id $agentPrincipalId `
                --scope $accountId --role $roleName --query '[0].id' -o tsv
            if (-not $assignment) {
                Invoke-Az role assignment create --subscription $SubscriptionId --assignee-object-id $agentPrincipalId `
                    --assignee-principal-type ServicePrincipal --role $roleName --scope $accountId -o none | Out-Null
            }
        }

        $status = ''
        for ($attempt = 0; $attempt -lt 60; $attempt++) {
            $item = Invoke-Az rest --subscription $SubscriptionId --method get --url "$endpoint/agents/$name/versions/$($version)?api-version=v1" `
                --resource 'https://ai.azure.com' -o json
            $status = ($item | Out-String | ConvertFrom-Json).status
            if ($status -eq 'active') { break }
            if ($status -eq 'failed') { throw "Hosted agent '$name' version $version failed to provision: $item" }
            Start-Sleep -Seconds 10
        }
        if ($status -ne 'active') { throw "Timed out waiting for hosted agent '$name' version $version (status: $status)." }

        Set-AgentRouting $agentUrl @{ version_selection_rules = @(@{ agent_version = "$version"; traffic_percentage = 100; type = 'FixedRatio' }) }
    }
    try {
        Test-Agent $name $role
    } catch {
        $failure = $_
        if (-not $VerifyOnly -and $existingAgent.agent_endpoint.version_selector) {
            try {
                Set-AgentRouting $agentUrl $existingAgent.agent_endpoint.version_selector
                Write-Warning "Restored the previous endpoint version selector of '$name' after the smoke test failed."
            } catch {
                throw "$failure. Restoring the previous endpoint selector of '$name' also failed: $_"
            }
        }
        throw $failure
    }
}
