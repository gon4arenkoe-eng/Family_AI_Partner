$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $repoRoot ".env"
if (-not (Test-Path -LiteralPath $envPath)) {
    throw "Project .env file is missing."
}

foreach ($line in Get-Content -LiteralPath $envPath) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') {
        $name = $Matches[1]
        $value = $Matches[2].Trim()
        if ($value.Length -ge 2 -and $value.StartsWith('"') -and $value.EndsWith('"')) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        [Environment]::SetEnvironmentVariable($name, $value, "Process")
    }
}

if ([string]::IsNullOrWhiteSpace($env:FAMAI_DEVICE_AGENT_TOKEN)) {
    throw "FAMAI_DEVICE_AGENT_TOKEN is not set in .env."
}

# Listen for Docker Desktop traffic. Windows Firewall limits inbound connections
# to Docker bridge/desktop subnets; never expose this port through router forwarding.
$env:FAMAI_DEVICE_AGENT_HOST = "0.0.0.0"
$env:FAMAI_DEVICE_AGENT_PORT = "8765"
if ([string]::IsNullOrWhiteSpace($env:FAMAI_DEVICE_CONTROL_MODE)) {
    $env:FAMAI_DEVICE_CONTROL_MODE = "scoped"
}

$pythonPath = Join-Path $repoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $pythonPath)) {
    $python = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($null -eq $python) { throw "Python was not found. Install Python or create the project .venv first." }
    $pythonPath = $python.Source
}

$logsPath = Join-Path $repoRoot "logs"
New-Item -ItemType Directory -Path $logsPath -Force | Out-Null
$stdoutPath = Join-Path $logsPath "device-agent.stdout.log"
$stderrPath = Join-Path $logsPath "device-agent.stderr.log"
$existing = Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue
if ($existing) { throw "Port 8765 is already in use; the agent was not started." }

$process = Start-Process -FilePath $pythonPath `
    -ArgumentList @("-m", "apps.device_agent.main") `
    -WorkingDirectory $repoRoot `
    -WindowStyle Hidden `
    -RedirectStandardOutput $stdoutPath `
    -RedirectStandardError $stderrPath `
    -PassThru
Start-Sleep -Seconds 2
if ($process.HasExited) {
    throw "Device agent exited during startup. See logs/device-agent.stderr.log."
}
Write-Host "Computer agent started (PID $($process.Id)); control mode: $env:FAMAI_DEVICE_CONTROL_MODE."
