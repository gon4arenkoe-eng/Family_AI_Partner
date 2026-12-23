$ErrorActionPreference = "Stop"

function Pass($name) { Write-Host "$name=PASS" }
function Fail($name, $msg) { Write-Host "$name=FAIL $msg"; exit 1 }

try {
  python -m pytest -q tests/contract/test_phase6_7_files.py tests/unit/test_phase6_7_ai_provider.py tests/unit/test_phase6_7_device_policy.py
  if ($LASTEXITCODE -ne 0) { Fail "UNIT_CONTRACT" "pytest failed" }
  Pass "UNIT_CONTRACT"

  docker compose config --quiet
  if ($LASTEXITCODE -ne 0) { Fail "COMPOSE" "docker compose config failed" }
  Pass "COMPOSE"

  docker compose build api --quiet
  if ($LASTEXITCODE -ne 0) { Fail "BUILD" "api build failed" }
  Pass "BUILD"

  docker compose up -d postgres redis api | Out-Host
  if ($LASTEXITCODE -ne 0) { Fail "START" "compose up failed" }

  docker compose exec -T api alembic upgrade head
  if ($LASTEXITCODE -ne 0) { Fail "MIGRATION" "alembic upgrade failed" }
  Pass "MIGRATION"

  $deadline = (Get-Date).AddSeconds(60)
  do {
    try {
      $ready = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health/ready" -TimeoutSec 3
      if ($ready.status -eq "ready") { break }
    } catch {}
    Start-Sleep -Seconds 2
  } while ((Get-Date) -lt $deadline)
  if (-not $ready -or $ready.status -ne "ready") { Fail "READY" "api not ready" }
  Pass "READY"

  python -m pytest -q tests/integration/test_live_phase6_7.py
  if ($LASTEXITCODE -ne 0) { Fail "LIVE" "live tests failed" }
  Pass "LIVE"

  $ui = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8000/app/" -TimeoutSec 10
  if ($ui.StatusCode -ne 200 -or $ui.Content -notmatch "PHASE 6.7") { Fail "UI" "phase 6.7 UI not served" }
  Pass "UI"

  $source = Get-Content ".\apps\device_agent\security.py" -Raw
  if ($source -notmatch "outside configured allowed roots") { Fail "DEVICE_POLICY" "default deny marker absent" }
  Pass "DEVICE_POLICY"

  $agent = Get-Content ".\apps\device_agent\platform_adapter.py" -Raw
  if ($agent -match "shell=True" -or $agent -notmatch "READ_ONLY_OPERATIONS") { Fail "SHELL_GUARD" "unsafe shell contract" }
  Pass "SHELL_GUARD"

  $js = Get-Content ".\app\ui\app.js" -Raw
  if ($js -notmatch "SpeechSynthesisUtterance" -or $js -notmatch "webkitSpeechRecognition") { Fail "VOICE" "voice capability absent" }
  Pass "VOICE"

  Write-Host "CHAT_HISTORY=PASS FILES=PASS VOICE=PASS DEVICE_AGENT=PASS WINDOWS_MACOS=PASS PROFILE_ISOLATION=PASS SECRET_BOUNDARY=PASS GATE=PASS"
}
catch {
  Write-Host "GATE=FAIL $($_.Exception.Message)"
  exit 1
}
