$ErrorActionPreference = 'Stop'
$root = Join-Path ([IO.Path]::GetTempPath()) "r2p-deploy-test-$([guid]::NewGuid().ToString('N'))"
New-Item -ItemType Directory -Path (Join-Path $root 'scripts') -Force | Out-Null
Copy-Item (Join-Path $PSScriptRoot '..' 'deploy-hosted-agents.ps1') (Join-Path $root 'scripts')
Copy-Item (Join-Path $PSScriptRoot '..' 'deploy.ps1') (Join-Path $root 'scripts')
foreach ($context in @('services/estate', 'services/partners', 'services/api', 'web')) {
    New-Item -ItemType Directory -Path (Join-Path $root $context) -Force | Out-Null
    Set-Content -Path (Join-Path $root $context 'Dockerfile') -Value 'FROM scratch'
    Set-Content -Path (Join-Path $root $context '.dockerignore') -Value ''
}
@{
    foundryProjectEndpoint = 'https://foundry.example/api/projects/test'
    foundryAccountName = 'account'
    foundryProjectName = 'project'
    acrName = 'registry'
    acrLoginServer = 'registry.example'
} | ConvertTo-Json | Set-Content (Join-Path $root '.azure-outputs.json')

class MockHttpException : System.Exception {
    [object]$Response
    MockHttpException([int]$status) : base("HTTP $status") {
        $this.Response = [pscustomobject]@{ StatusCode = $status }
    }
}

function global:az {
    $global:LASTEXITCODE = 0
    $command = $args -join ' '
    $global:calls.Add("az $command")
    if ($command -like 'account get-access-token*') { return 'token' }
    if ($command -like 'account show*--query user.type*') {
        return $(if ($global:servicePrincipal) { 'servicePrincipal' } else { 'user' })
    }
    if ($command -like 'account show*') { return 'app-id' }
    if ($command -like 'ad sp show*') { return 'deployer-principal' }
    if ($command -like 'ad signed-in-user show*') {
        if ($global:servicePrincipal) { $global:LASTEXITCODE = 1; return }
        return 'user-principal'
    }
    if ($command -like 'deployment group show*' -or $command -like 'deployment group create*') {
        return '{"acrName":{"value":"registry"},"acrLoginServer":{"value":"registry.example"},"foundryAccountName":{"value":"account"},"foundryProjectName":{"value":"project"},"foundryProjectEndpoint":{"value":"https://foundry.example/api/projects/test"},"webUrl":{"value":"https://web.example"}}'
    }
    if ($command -like 'containerapp show*') { return 'registry.example/image:existing' }
    if ($command -like 'acr build*') { return 'run-id' }
    if ($command -like 'acr task show-run*') { return 'Succeeded' }
    if ($command -like 'acr show*') { return '/registry' }
    if ($command -like 'resource show*') { return 'project-principal' }
    if ($command -like 'role assignment list*') {
        if ($command -like '*deployer-principal*' -and $global:deployerRoleExists) { return 'existing-role' }
        return ''
    }
    if ($command -like 'role assignment create*deployer-principal*' -and $global:assignmentFails) {
        $global:LASTEXITCODE = 1
        return
    }
    if ($command -like 'rest *--method post*') {
        $global:agentExists = $true
        if ($command -like '*agents/r2p-*/versions?*') { return '{"version":"2"}' }
        return '{"versions":{"latest":{"version":"1"}}}'
    }
    if ($command -like 'rest *--method get*') {
        if ($global:failedVersion) { return '{"status":"failed"}' }
        return '{"status":"active"}'
    }
}

function global:Invoke-RestMethod {
    param($Method, $Uri, $Headers, $ContentType, $Body, $TimeoutSec)
    $global:calls.Add("$Method $Uri")
    if ($Method -eq 'Get') {
        if ($global:unauthorized) { throw [MockHttpException]::new(403) }
        if ($global:serverError) { throw [MockHttpException]::new(500) }
        if ($global:forbiddenAttempts -gt 0) {
            $global:forbiddenAttempts--
            throw [MockHttpException]::new(403)
        }
        if (-not $global:agentExists) { throw [MockHttpException]::new(404) }
        return [pscustomobject]@{
            instance_identity = @{ principal_id = 'agent-principal' }
            agent_endpoint = @{ version_selector = @{ version_selection_rules = @(@{ agent_version = '1'; traffic_percentage = 100; type = 'FixedRatio' }) } }
        }
    }
    $input = ($Body | ConvertFrom-Json).input | ConvertFrom-Json
    if ($Headers['X-Correlation-Id'] -ne $input.correlationId) { throw 'Correlation ID mismatch.' }
    $global:tasks.Add("$($Uri.Split('/')[-5]):$($input.task)")
    $output = switch ($input.task) {
        'classify' { @{ requestType = 'sales-order'; language = 'en'; confidence = 0.9 } }
        'extract' { @{ lines = @(); clientReference = $null } }
        'map-edit' { @{ optionId = 'opt-a'; confidence = 0.8 } }
        default { 'Checked text.' }
    }
    if ($global:invalidResponse -and $input.task -eq 'classify') { $output.confidence = 2 }
    $envelope = @{ task = $input.task; output = $output; model = 'gpt-5-mini'; tokensIn = 10; tokensOut = 5 }
    return @{ output = @(@{ type = 'message'; content = @(@{ type = 'output_text'; text = ($envelope | ConvertTo-Json -Compress) }) }) }
}

function global:Start-Sleep { param($Seconds) }

function Reset-Mocks([bool]$exists = $false) {
    $global:calls = [System.Collections.Generic.List[string]]::new()
    $global:agentExists = $exists
    $global:unauthorized = $false
    $global:forbiddenAttempts = 0
    $global:servicePrincipal = $false
    $global:deployerRoleExists = $false
    $global:assignmentFails = $false
    $global:serverError = $false
    $global:failedVersion = $false
    $global:invalidResponse = $false
    $global:tasks = [System.Collections.Generic.List[string]]::new()
}

function Assert-Call([string]$pattern) {
    if (-not @($global:calls | Where-Object { $_ -like $pattern }).Count) {
        throw "Expected call matching $pattern. Calls: $($global:calls -join '; ')"
    }
}

function Assert-Fails([scriptblock]$action, [string]$pattern) {
    try { & $action } catch {
        if ("$_" -like $pattern) { return }
        throw
    }
    throw "Expected failure matching $pattern"
}

$script = Join-Path $root 'scripts/deploy-hosted-agents.ps1'
try {
    Reset-Mocks
    & $script -AutoVersion
    Assert-Call 'az rest *--method post*agents?api-version=v1*'
    Assert-Call 'az role assignment create *agent-principal*'
    Assert-Call 'az role assignment list *agent-principal*--role 53ca6127-db72-4b80-b1b0-d745d6d5456d*'
    Assert-Call 'az role assignment create *agent-principal*--role 53ca6127-db72-4b80-b1b0-d745d6d5456d*'
    Assert-Call 'az rest *--method patch*'
    Assert-Call 'Post */endpoint/protocols/openai/responses?api-version=v1'
    if (@($global:calls | Where-Object { $_ -like 'az acr build*hosted-agents:*' }).Count -ne 1) { throw 'Expected one shared image build.' }
    if (@($global:calls | Where-Object { $_ -like 'az rest *--method patch*' }).Count -ne 5) { throw 'Expected five routed agents.' }
    $expected = 'r2p-intake:classify r2p-extraction:extract r2p-orchestrator:justify r2p-assistant:map-edit r2p-communication:polish'
    if (($global:tasks -join ' ') -ne $expected) { throw "Unexpected smoke tests: $($global:tasks -join ' ')" }

    Reset-Mocks $true
    & $script -AutoVersion -Roles communication
    Assert-Call 'az rest *--method post*agents/r2p-communication/versions?api-version=v1*'
    if (($global:tasks -join ' ') -ne 'r2p-communication:polish') { throw 'Deployed roles that were not requested.' }

    Reset-Mocks $true
    & $script -VerifyOnly
    if (@($global:calls | Where-Object { $_ -like 'az acr build*' -or $_ -like 'az rest *--method patch*' }).Count) {
        throw 'VerifyOnly changed the agent.'
    }

    Reset-Mocks
    Assert-Fails { & $script -VerifyOnly } '*does not exist*'

    Reset-Mocks
    $global:unauthorized = $true
    Assert-Fails { & $script -AutoVersion } '*403*'
    if (@($global:calls | Where-Object { $_ -like 'Get *' }).Count -ne 12) { throw 'Expected bounded authorization retries.' }
    if (@($global:calls | Where-Object { $_ -like 'az acr build*' }).Count) { throw 'Built image after an authorization failure.' }

    Reset-Mocks $true
    $global:forbiddenAttempts = 2
    & $script -VerifyOnly -Roles intake
    if (@($global:calls | Where-Object { $_ -like 'Get *' }).Count -ne 3) { throw 'Did not retry authorization propagation.' }

    Reset-Mocks
    $global:serverError = $true
    Assert-Fails { & $script -AutoVersion } '*500*'
    if (@($global:calls | Where-Object { $_ -like 'Get *' }).Count -ne 1) { throw 'Retried an unrelated server error.' }

    Reset-Mocks $true
    $global:failedVersion = $true
    Assert-Fails { & $script -AutoVersion } '*failed to provision*'
    if (@($global:calls | Where-Object { $_ -like 'az rest *--method patch*' }).Count) { throw 'Routed a failed version.' }

    Reset-Mocks $true
    $global:invalidResponse = $true
    Assert-Fails { & $script -VerifyOnly } '*invalid classify*'

    Reset-Mocks $true
    $global:invalidResponse = $true
    Assert-Fails { & $script -AutoVersion } '*invalid classify*'
    if (@($global:calls | Where-Object { $_ -like 'az rest *--method patch*' }).Count -ne 2) {
        throw 'Did not restore the previous endpoint selector.'
    }

    $deploy = Join-Path $root 'scripts/deploy.ps1'
    Reset-Mocks $true
    $global:servicePrincipal = $true
    & $deploy -SkipInfra -SkipBuild -SkipSmokeTest -Tag test
    Assert-Call 'az ad sp show --id app-id --query id -o tsv'
    Assert-Call 'az role assignment list *deployer-principal*--scope */accounts/account/projects/project --include-inherited --role eadc314b-1a2d-4efa-be10-5d325db5065e*'
    Assert-Call 'az role assignment create *deployer-principal*--role eadc314b-1a2d-4efa-be10-5d325db5065e --scope */accounts/account/projects/project*'

    Reset-Mocks $true
    $global:servicePrincipal = $true
    $global:deployerRoleExists = $true
    & $deploy -SkipInfra -SkipBuild -SkipSmokeTest -Tag test
    if (@($global:calls | Where-Object { $_ -like 'az role assignment create *deployer-principal*' }).Count) {
        throw 'Created a duplicate deployer role assignment.'
    }

    Reset-Mocks
    $global:servicePrincipal = $true
    $global:assignmentFails = $true
    Assert-Fails { & $deploy -SkipInfra -SkipSmokeTest -Tag test } '*failed with exit code 1*'
    if (@($global:calls | Where-Object { $_ -like 'az acr build*' }).Count) {
        throw 'Built images after the deployer role assignment failed.'
    }

    Reset-Mocks
    & $deploy -SkipInfra -SkipSmokeTest -Tag test
    Assert-Call 'az acr build *hosted-agents:*'
    Assert-Call 'az rest *--method post*agents?api-version=v1*'
    Assert-Call 'az deployment group create *foundryAgentPrefix=r2p*'
    $smokeIndex = $global:calls.FindIndex([Predicate[string]]{ param($call) $call -like 'Post */endpoint/protocols/openai/responses*' })
    $deployIndex = $global:calls.FindIndex([Predicate[string]]{ param($call) $call -like 'az deployment group create*' })
    if ($smokeIndex -lt 0 -or $deployIndex -le $smokeIndex) { throw 'Apps deployed before the hosted agents were verified.' }

    Reset-Mocks $true
    & $deploy -SkipInfra -SkipBuild -SkipSmokeTest -Tag test
    Assert-Call 'Post */endpoint/protocols/openai/responses?api-version=v1'
    Assert-Call 'az deployment group create *foundryAgentPrefix=r2p*'

    Reset-Mocks $true
    $global:invalidResponse = $true
    Assert-Fails { & $deploy -SkipInfra -SkipBuild -SkipSmokeTest -Tag test } '*invalid classify*'
    if (@($global:calls | Where-Object { $_ -like 'az deployment group create*' }).Count) {
        throw 'Deployed apps after the hosted-agent smoke test failed.'
    }

    Reset-Mocks
    $global:servicePrincipal = $true
    & $deploy -SkipInfra -SkipBuild -SkipSmokeTest -Tag test -FoundryAgentPrefix ''
    if (@($global:calls | Where-Object { $_ -like 'az ad sp show*' -or $_ -like 'az role assignment *deployer-principal*' }).Count) {
        throw 'Granted hosted-agent permissions when explicitly disabled.'
    }
    if (@($global:calls | Where-Object { $_ -like 'Post */endpoint/protocols/openai/responses*' }).Count) {
        throw 'Attempted to verify hosted agents when explicitly disabled.'
    }
    Assert-Call 'az deployment group create *'
    Write-Host 'Hosted agents deployment tests passed.'
} finally {
    Remove-Item -LiteralPath (Join-Path $root 'scripts/deploy-hosted-agents.ps1') -Force
    Remove-Item -LiteralPath (Join-Path $root 'scripts/deploy.ps1') -Force
    Remove-Item -LiteralPath (Join-Path $root '.azure-outputs.json') -Force
    Remove-Item -LiteralPath (Join-Path $root 'scripts') -Force
    foreach ($context in @('services/estate', 'services/partners', 'services/api', 'web')) {
        Remove-Item -LiteralPath (Join-Path $root $context 'Dockerfile') -Force
        Remove-Item -LiteralPath (Join-Path $root $context '.dockerignore') -Force
        Remove-Item -LiteralPath (Join-Path $root $context) -Force
    }
    Remove-Item -LiteralPath (Join-Path $root 'services') -Force
    Remove-Item -LiteralPath $root -Force
}
