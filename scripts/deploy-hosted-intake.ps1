<#
.SYNOPSIS
  Build, register and verify the read-only intake classifier with Foundry Agent Service.
.EXAMPLE
  scripts\deploy-hosted-intake.ps1
  scripts\deploy-hosted-intake.ps1 -NewVersion
#>
[CmdletBinding()]
param(
    [string]$ResourceGroup = 'rg-request2process-demo',
    [string]$SubscriptionId = 'bb766161-890c-4a8e-9c63-981b510e4e38',
    [ValidatePattern('^[A-Za-z0-9_-]+$')]
    [string]$AgentName = 'r2p-intake',
    [string]$Model = 'gpt-5-mini',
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

function Invoke-Az {
    $result = & az @args
    if ($LASTEXITCODE -ne 0) { throw "Azure CLI failed with exit code $LASTEXITCODE." }
    return $result
}

function Set-AgentRouting($selector) {
    $routing = @{ agent_endpoint = @{ version_selector = $selector; protocol_configuration = @{ responses = @{} } } }
    $bodyFile = [IO.Path]::GetTempFileName()
    try {
        [IO.File]::WriteAllText($bodyFile, ($routing | ConvertTo-Json -Depth 20), [Text.UTF8Encoding]::new($false))
        Invoke-Az rest --subscription $SubscriptionId --method patch --url $agentUrl --resource 'https://ai.azure.com' `
            --headers 'Content-Type=application/merge-patch+json' --body "@$bodyFile" -o none | Out-Null
    } finally {
        Remove-Item -LiteralPath $bodyFile -Force
    }
}

$token = Invoke-Az account get-access-token --subscription $SubscriptionId --resource 'https://ai.azure.com' --query accessToken -o tsv
if (-not $token) { throw 'Could not obtain a Foundry access token.' }
$headers = @{ Authorization = "Bearer $token" }
$agentUrl = "$endpoint/agents/$($AgentName)?api-version=v1"
$existingAgent = $null
try {
    $existingAgent = Invoke-RestMethod -Method Get -Uri $agentUrl -Headers $headers
} catch {
    if ($_.Exception.Response.StatusCode -ne 404) { throw }
}
if ($VerifyOnly -and -not $existingAgent) {
    throw "Hosted agent '$AgentName' does not exist. Run a full deployment first."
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

    $tag = "intake-$(Get-Date -Format 'yyyyMMddHHmmss')"
    $image = "$($o.acrLoginServer)/hosted-intake:$tag"
    Invoke-Az acr build --registry $o.acrName --subscription $SubscriptionId --image "hosted-intake:$tag" `
        (Join-Path $repoRoot 'services\hosted-intake') | Out-Host

    $definition = @{
        kind = 'hosted'
        container_configuration = @{ image = $image }
        cpu = '1'
        memory = '2Gi'
        protocol_versions = @(@{ protocol = 'responses'; version = '2.0.0' })
        environment_variables = @{ AZURE_AI_MODEL_DEPLOYMENT_NAME = $Model; PYTHONNOUSERSITE = '1' }
    }
    $createVersion = $NewVersion -or ($AutoVersion -and $existingAgent)
    $body = if ($createVersion) { @{ definition = $definition } } else { @{ name = $AgentName; definition = $definition } }
    $url = if ($createVersion) { "$endpoint/agents/$AgentName/versions?api-version=v1" } else { "$endpoint/agents?api-version=v1" }
    $bodyFile = [IO.Path]::GetTempFileName()
    try {
        [IO.File]::WriteAllText($bodyFile, ($body | ConvertTo-Json -Depth 10), [Text.UTF8Encoding]::new($false))
        $created = Invoke-Az rest --subscription $SubscriptionId --method post --url $url --resource 'https://ai.azure.com' --body "@$bodyFile" -o json
    } finally {
        Remove-Item -LiteralPath $bodyFile -Force
    }
    $createdAgent = $created | Out-String | ConvertFrom-Json
    $version = if ($createVersion) { $createdAgent.version } else { $createdAgent.versions.latest.version }
    if (-not $version) { throw 'Foundry did not return an agent version; inspect the agent before retrying.' }

    $agentPrincipalId = ''
    for ($attempt = 0; $attempt -lt 12 -and -not $agentPrincipalId; $attempt++) {
        $agentDetails = Invoke-RestMethod -Method Get -Uri $agentUrl -Headers $headers
        $agentPrincipalId = $agentDetails.instance_identity.principal_id
        if (-not $agentPrincipalId) { Start-Sleep -Seconds 5 }
    }
    if (-not $agentPrincipalId) { throw "Hosted agent '$AgentName' has no instance identity." }
    foreach ($roleName in @('Azure AI User', 'Cognitive Services OpenAI User')) {
        $role = Invoke-Az role assignment list --subscription $SubscriptionId --assignee-object-id $agentPrincipalId `
            --scope $accountId --role $roleName --query '[0].id' -o tsv
        if (-not $role) {
            Invoke-Az role assignment create --subscription $SubscriptionId --assignee-object-id $agentPrincipalId `
                --assignee-principal-type ServicePrincipal --role $roleName --scope $accountId -o none | Out-Null
        }
    }

    $status = ''
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        $item = Invoke-Az rest --subscription $SubscriptionId --method get --url "$endpoint/agents/$AgentName/versions/$($version)?api-version=v1" `
            --resource 'https://ai.azure.com' -o json
        $status = ($item | Out-String | ConvertFrom-Json).status
        if ($status -eq 'active') { break }
        if ($status -eq 'failed') { throw "Hosted agent version $version failed to provision: $item" }
        Start-Sleep -Seconds 10
    }
    if ($status -ne 'active') { throw "Timed out waiting for hosted agent version $version (status: $status)." }

    Set-AgentRouting @{ version_selection_rules = @(@{ agent_version = "$version"; traffic_percentage = 100; type = 'FixedRatio' }) }
}

$correlationId = "deploy-$([guid]::NewGuid().ToString('N'))"
$inputJson = @{ subject = 'Order'; body = 'Please deliver 10 items'; correlationId = $correlationId } | ConvertTo-Json -Compress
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
        $classification = $envelope.classification
        if ($envelope.model -ne $Model -or $classification.requestType -notin @(
                'sales-order', 'order-change', 'order-status-query', 'claim', 'supplier-confirmation', 'service-request', 'off-topic'
            ) -or $classification.language -notin @('fr', 'en', 'es') -or
            $classification.confidence -isnot [ValueType] -or $classification.confidence -is [bool] -or
            $classification.confidence -lt 0 -or $classification.confidence -gt 1 -or
            $envelope.tokensIn -isnot [long] -or $envelope.tokensIn -lt 0 -or
            $envelope.tokensOut -isnot [long] -or $envelope.tokensOut -lt 0) {
            throw 'Hosted agent returned an invalid classification, model or usage.'
        }
        Write-Host "Hosted agent $AgentName passed the classification smoke test."
        return
    } catch {
        $lastError = $_
        if ($attempt -lt 11) { Start-Sleep -Seconds 10 }
    }
}
if (-not $VerifyOnly -and $existingAgent.agent_endpoint.version_selector) {
    try {
        Set-AgentRouting $existingAgent.agent_endpoint.version_selector
        Write-Warning 'Restored the previous hosted-agent endpoint version selector after the smoke test failed.'
    } catch {
        throw "Hosted agent '$AgentName' failed the classification smoke test: $lastError. Restoring the previous endpoint selector also failed: $_"
    }
}
throw "Hosted agent '$AgentName' failed the classification smoke test: $lastError"
