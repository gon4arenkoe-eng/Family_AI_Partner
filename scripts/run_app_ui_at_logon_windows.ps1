$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$url = if ($env:FAMAI_APP_URL) { $env:FAMAI_APP_URL } else { "http://127.0.0.1:8000/app/" }
$logPath = Join-Path $repoRoot "logs\famai-ui-startup.log"
New-Item -ItemType Directory -Path (Split-Path -Parent $logPath) -Force | Out-Null

for ($attempt = 1; $attempt -le 120; $attempt++) {
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8000/health/ready" -TimeoutSec 5
        if ($response.StatusCode -eq 200) {
            Start-Process $url
            Add-Content -LiteralPath $logPath -Value "[$(Get-Date -Format o)] Opened FamAI in the default browser: $url"
            exit 0
        }
    } catch {
        Start-Sleep -Seconds 5
    }
}

Add-Content -LiteralPath $logPath -Value "[$(Get-Date -Format o)] FamAI API did not become ready; browser was not opened."
exit 1
