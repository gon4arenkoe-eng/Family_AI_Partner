$ErrorActionPreference = "Continue"
$repoRoot = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $repoRoot ".env"
$logPath = Join-Path $repoRoot "logs\device-agent-service.log"
New-Item -ItemType Directory -Path (Split-Path -Parent $logPath) -Force | Out-Null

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
$env:FAMAI_DEVICE_AGENT_HOST = "0.0.0.0"
$env:FAMAI_DEVICE_AGENT_PORT = "8765"
if ([string]::IsNullOrWhiteSpace($env:FAMAI_DEVICE_CONTROL_MODE)) {
    $env:FAMAI_DEVICE_CONTROL_MODE = "scoped"
}

$pythonPath = Join-Path $repoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $pythonPath)) {
    $python = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($null -eq $python) { throw "Python was not found." }
    $pythonPath = $python.Source
}

while ($true) {
    Add-Content -LiteralPath $logPath -Value "[$(Get-Date -Format o)] Starting device agent ($env:FAMAI_DEVICE_CONTROL_MODE mode)."
    & $pythonPath -m apps.device_agent.main *>> $logPath
    $exitCode = $LASTEXITCODE
    Add-Content -LiteralPath $logPath -Value "[$(Get-Date -Format o)] Device agent exited with code $exitCode; restarting in 5 seconds."
    Start-Sleep -Seconds 5
}
