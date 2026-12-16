<#
.SYNOPSIS
  Runs the Request2Process demonstrator locally (estate 18001, partners 18002, api 18000, web 5173).

.DESCRIPTION
  Local ports are 1800x because this host reserves TCP 7921-8020; containers keep 8000-8002.
  Starts each back end with uvicorn from its own .venv (created and populated from requirements.txt if
  missing) and the Vite dev server, as background processes. PIDs go to .local-pids.json and logs to
  .local-logs\. Use -Stop to stop everything that was started.

.EXAMPLE
  scripts\run-local.ps1                # deterministic mode (no LLM)
  scripts\run-local.ps1 -UseFoundry    # use the Foundry endpoints from .azure-outputs.json (az login credentials)
  scripts\run-local.ps1 -Stop
#>
[CmdletBinding()]
param(
    [switch]$Stop,
    [switch]$UseFoundry,
    [switch]$NoWeb
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$pidFile = Join-Path $repoRoot '.local-pids.json'
$logDir = Join-Path $repoRoot '.local-logs'

function Stop-ProcessTree([int]$ProcessId) {
    # venv python.exe and npm.cmd spawn child processes, so stop the whole tree.
    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId = $ProcessId" -ErrorAction SilentlyContinue
    foreach ($child in $children) { Stop-ProcessTree -ProcessId $child.ProcessId }
    if (Get-Process -Id $ProcessId -ErrorAction SilentlyContinue) {
        Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
    }
}

function Stop-All {
    if (-not (Test-Path $pidFile)) { Write-Host 'Nothing to stop (.local-pids.json not found).'; return }
    $entries = Get-Content $pidFile -Raw | ConvertFrom-Json
    foreach ($p in $entries.PSObject.Properties) {
        Write-Host "Stopping $($p.Name) (PID $($p.Value))"
        Stop-ProcessTree -ProcessId ([int]$p.Value)
    }
    Remove-Item $pidFile -Force
}

if ($Stop) { Stop-All; return }

if (Test-Path $pidFile) {
    Write-Warning 'Processes from a previous run are recorded in .local-pids.json; stopping them first.'
    Stop-All
}

New-Item -ItemType Directory -Force -Path $logDir | Out-Null

# --- Environment (inherited by the child processes) ------------------------------------------------
$env:ESTATE_URL = 'http://localhost:18001'
$env:PARTNERS_URL = 'http://localhost:18002'
$env:PYTHONUNBUFFERED = '1'

if ($UseFoundry) {
    $outputsFile = Join-Path $repoRoot '.azure-outputs.json'
    if (-not (Test-Path $outputsFile)) { throw '.azure-outputs.json not found; run scripts\deploy.ps1 first.' }
    $o = Get-Content $outputsFile -Raw | ConvertFrom-Json
    $env:FOUNDRY_OPENAI_ENDPOINT = $o.foundryOpenAiEndpoint
    $env:FOUNDRY_ENDPOINT = $o.foundryEndpoint
    $env:FOUNDRY_PROJECT_ENDPOINT = $o.foundryProjectEndpoint
    $env:MODEL_SMALL = 'gpt-4o-mini'
    $env:MODEL_STANDARD = 'gpt-4o-mini'
    $env:MODEL_REASONING = 'gpt-5-mini'
    Remove-Item Env:AZURE_CLIENT_ID -ErrorAction SilentlyContinue  # use az login credentials locally
    Write-Host "Foundry enabled: $($env:FOUNDRY_OPENAI_ENDPOINT)"
} else {
    foreach ($v in 'FOUNDRY_OPENAI_ENDPOINT', 'FOUNDRY_ENDPOINT', 'FOUNDRY_PROJECT_ENDPOINT') {
        Remove-Item "Env:$v" -ErrorAction SilentlyContinue
    }
    Write-Host 'Foundry disabled (deterministic fallbacks). Use -UseFoundry to call the deployed models.'
}

# --- Helpers ---------------------------------------------------------------------------------------
function Get-BasePython {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.12 -c 'import sys' 2>$null
        if ($LASTEXITCODE -eq 0) { return @('py', '-3.12') }
    }
    return @('python')
}

function Initialize-Venv([string]$ServiceDir) {
    $python = Join-Path $ServiceDir '.venv\Scripts\python.exe'
    if (-not (Test-Path $python)) {
        Write-Host "  creating .venv in $ServiceDir"
        $base = Get-BasePython
        & $base[0] @($base | Select-Object -Skip 1) -m venv (Join-Path $ServiceDir '.venv')
        if ($LASTEXITCODE -ne 0) { throw "venv creation failed in $ServiceDir" }
        # pip uses the machine/user pip.ini, which points at the Microsoft protected feed.
        & $python -m pip install --quiet --upgrade pip
        & $python -m pip install --quiet -r (Join-Path $ServiceDir 'requirements.txt')
        if ($LASTEXITCODE -ne 0) { throw "pip install failed in $ServiceDir" }
    }
    return $python
}

$pids = [ordered]@{}
$backends = [ordered]@{
    estate   = 18001
    partners = 18002
    api      = 18000
}

foreach ($name in $backends.Keys) {
    $dir = Join-Path $repoRoot "services\$name"
    if (-not (Test-Path (Join-Path $dir 'requirements.txt'))) {
        Write-Warning "Skipping $name`: services\$name\requirements.txt not found."
        continue
    }
    $port = $backends[$name]
    Write-Host "Starting $name on http://localhost:$port"
    $python = Initialize-Venv $dir
    $proc = Start-Process -FilePath $python `
        -ArgumentList '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$port" `
        -WorkingDirectory $dir -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $logDir "$name.out.log") `
        -RedirectStandardError (Join-Path $logDir "$name.err.log")
    $pids[$name] = $proc.Id
}

if (-not $NoWeb) {
    $webDir = Join-Path $repoRoot 'web'
    if (Test-Path (Join-Path $webDir 'package.json')) {
        if (-not (Test-Path (Join-Path $webDir 'node_modules'))) {
            Write-Host '  installing web dependencies (web/.npmrc points at the protected npm feed)'
            Push-Location $webDir
            try {
                if (Test-Path 'package-lock.json') { & npm ci } else { & npm install }
                if ($LASTEXITCODE -ne 0) { throw 'npm install failed' }
            } finally { Pop-Location }
        }
        Write-Host 'Starting web on http://localhost:5173'
        $proc = Start-Process -FilePath 'npm.cmd' -ArgumentList 'run', 'dev' `
            -WorkingDirectory $webDir -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput (Join-Path $logDir 'web.out.log') `
            -RedirectStandardError (Join-Path $logDir 'web.err.log')
        $pids['web'] = $proc.Id
    } else {
        Write-Warning 'Skipping web: web\package.json not found.'
    }
}

$pids | ConvertTo-Json | Set-Content -Path $pidFile -Encoding utf8
Write-Host "PIDs written to $pidFile; logs in $logDir"

# --- Health check ----------------------------------------------------------------------------------
foreach ($name in $backends.Keys) {
    if (-not $pids.Contains($name)) { continue }
    $url = "http://localhost:$($backends[$name])/health"
    $healthy = $false
    for ($i = 0; $i -lt 30 -and -not $healthy; $i++) {
        try { $healthy = (Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 }
        catch { Start-Sleep -Seconds 1 }
    }
    if ($healthy) { Write-Host "  OK   $url" -ForegroundColor Green }
    else { Write-Host "  FAIL $url (see .local-logs\$name.err.log)" -ForegroundColor Red }
}
if ($pids.Contains('web')) { Write-Host 'Control tower: http://localhost:5173' -ForegroundColor Green }
Write-Host 'Stop everything with: scripts\run-local.ps1 -Stop'
