$ErrorActionPreference = "Continue"
$repoRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $repoRoot ".venv-voice\Scripts\python.exe"
$logPath = Join-Path $repoRoot "logs\fima-voice-runtime-utf8.log"
New-Item -ItemType Directory -Path (Split-Path -Parent $logPath) -Force | Out-Null

if (-not (Test-Path -LiteralPath $pythonPath)) {
    Add-Content -LiteralPath $logPath -Value "[$(Get-Date -Format o)] Voice Python environment is missing: $pythonPath"
    throw "Run scripts/bootstrap_voice_windows.ps1 before starting the voice runtime."
}

$apiBase = if ($env:FAMAI_API_BASE) { $env:FAMAI_API_BASE.TrimEnd('/') } else { "http://127.0.0.1:8000" }
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONUTF8 = "1"
# Prevent BLAS libraries from creating a worker per reported CPU core on Windows.
# RealtimeSTT's multiprocessing workers otherwise exhaust desktop memory on high-core hosts.
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:NUMEXPR_NUM_THREADS = "1"
$consecutiveFailures = 0
while ($true) {
    $ready = $false
    while (-not $ready) {
        try {
            $response = Invoke-WebRequest -UseBasicParsing -Uri "$apiBase/health/ready" -TimeoutSec 5
            $ready = ($response.StatusCode -eq 200)
        } catch {
            Add-Content -LiteralPath $logPath -Value "[$(Get-Date -Format o)] Waiting for FamAI API at $apiBase"
            Start-Sleep -Seconds 5
        }
    }

    $voskModelPath = if ($env:FAMAI_VOSK_MODEL_PATH) { $env:FAMAI_VOSK_MODEL_PATH } else { Join-Path $env:LOCALAPPDATA "FamAI\models\vosk-model-small-ru-0.22" }
    $voiceEngine = if ($env:FAMAI_STT_ENGINE) { $env:FAMAI_STT_ENGINE.Trim().ToLowerInvariant() } else { "auto" }
    if ($voiceEngine -eq "auto") {
        $voiceEngine = if (Test-Path -LiteralPath (Join-Path $voskModelPath "am\final.mdl")) { "vosk" } else { "realtimestt" }
    }
    $env:FAMAI_STT_ENGINE = $voiceEngine
    $env:FAMAI_TTS_ENGINE = "silero"
    $env:FAMAI_SILERO_VOICE = "eugene"
    $minFreeMemoryMb = if ($voiceEngine -eq "vosk") { 256 } else { 1536 }
    Add-Content -LiteralPath $logPath -Value "[$(Get-Date -Format o)] STT backend=$voiceEngine; model path=$voskModelPath."

    $memoryWarningLogged = $false
    while ($true) {
        $freeMemoryMb = [math]::Floor(
            (Get-CimInstance Win32_OperatingSystem -Property FreePhysicalMemory).FreePhysicalMemory / 1024
        )
        if ($freeMemoryMb -ge $minFreeMemoryMb) { break }
        if (-not $memoryWarningLogged) {
            Add-Content -LiteralPath $logPath -Value "[$(Get-Date -Format o)] Waiting for ${minFreeMemoryMb} MiB free memory before loading local speech models; currently ${freeMemoryMb} MiB available."
            $memoryWarningLogged = $true
        }
        Start-Sleep -Seconds 30
    }

    Add-Content -LiteralPath $logPath -Value "[$(Get-Date -Format o)] Starting local voice runtime; wake word: Фима."
    & $pythonPath -m apps.voice_runtime.runtime 2>&1 | ForEach-Object {
        Add-Content -LiteralPath $logPath -Encoding UTF8 -Value $_
    }
    $exitCode = $LASTEXITCODE
    Add-Content -LiteralPath $logPath -Value "[$(Get-Date -Format o)] Voice runtime exited with code $exitCode; restarting in 10 seconds."
    if ($exitCode -ne 0) {
        $consecutiveFailures++
        if ($consecutiveFailures -ge 3) {
            Add-Content -LiteralPath $logPath -Value "[$(Get-Date -Format o)] Voice runtime failed three times; stopping automatic retries until the next user sign-in."
            exit 1
        }
    } else {
        $consecutiveFailures = 0
    }
    Start-Sleep -Seconds 10
}
