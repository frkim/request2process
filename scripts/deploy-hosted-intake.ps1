<#
.SYNOPSIS
  Build and register the read-only intake classifier with Foundry Agent Service.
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
    [switch]$NewVersion
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$outputsFile = Join-Path $repoRoot '.azure-outputs.json'
if (-not (Test-Path $outputsFile)) { throw 'Deploy the platform first; .azure-outputs.json is missing.' }
$o = Get-Content $outputsFile -Raw | ConvertFrom-Json

function Invoke-Az {
    $result = & az @args
    if ($LASTEXITCODE -ne 0) { throw "Azure CLI failed with exit code $LASTEXITCODE." }
    return $result
}

$projectId = "/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup/providers/Microsoft.CognitiveServices/accounts/$($o.foundryAccountName)/projects/$($o.foundryProjectName)"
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
$body = if ($NewVersion) { @{ definition = $definition } } else { @{ name = $AgentName; definition = $definition } }
$endpoint = $o.foundryProjectEndpoint.TrimEnd('/')
$url = if ($NewVersion) { "$endpoint/agents/$AgentName/versions?api-version=v1" } else { "$endpoint/agents?api-version=v1" }
$bodyFile = [IO.Path]::GetTempFileName()
try {
    [IO.File]::WriteAllText($bodyFile, ($body | ConvertTo-Json -Depth 10), [Text.UTF8Encoding]::new($false))
    $created = Invoke-Az rest --subscription $SubscriptionId --method post --url $url --resource 'https://ai.azure.com' --body "@$bodyFile" -o json
} finally {
    Remove-Item -LiteralPath $bodyFile -Force
}
$createdAgent = $created | Out-String | ConvertFrom-Json
$version = if ($NewVersion) { $createdAgent.version } else { $createdAgent.versions.latest.version }
if (-not $version) { throw 'Foundry did not return an agent version; inspect the agent before retrying.' }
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
Write-Host "Hosted agent $AgentName version $version is active. Verify endpoint routing and run the smoke test in infra/README.md before enabling it in the API."
