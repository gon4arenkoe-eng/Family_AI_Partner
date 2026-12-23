$ErrorActionPreference = "Continue"

function Step([string]$name) {
    Write-Host ""
    Write-Host "=== $name ==="
}

Write-Host "Family AI Partner - PHASE 6.6 REAL PROFILES + CONVERSATIONAL AI GATE"

Step "1/6 Static, contract and unit tests"
& ".\.venv\Scripts\python.exe" -m compileall -q app tests scripts
if ($LASTEXITCODE -ne 0) { throw "Python compile failed." }

& ".\.venv\Scripts\python.exe" -m ruff check app tests scripts
if ($LASTEXITCODE -ne 0) { throw "Ruff failed." }

& ".\.venv\Scripts\python.exe" -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Static/unit/contract tests failed." }

Step "2/6 Rebuild without destructive reseed"
docker compose build api
if ($LASTEXITCODE -ne 0) { throw "API image build failed." }

docker compose up -d postgres redis api outbox-worker event-consumer scheduler prometheus grafana
if ($LASTEXITCODE -ne 0) { throw "Application startup failed." }

$ready = $null
for ($i = 0; $i -lt 45; $i++) {
    try {
        $ready = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health/ready" -TimeoutSec 3
        if ($ready.status -eq "ready") { break }
    } catch {}
    Start-Sleep -Seconds 1
}
if ($null -eq $ready -or $ready.status -ne "ready") {
    throw "API did not become ready."
}

$revision = docker compose exec -T postgres psql -U family_ai_app -d family_ai -tAc "SELECT version_num FROM alembic_version;"
if (($revision | Out-String).Trim() -ne "0006_phase6") {
    throw "Expected Alembic revision 0006_phase6, got $revision"
}

$env:RUN_LIVE_PHASE6_6_TESTS = "1"

Step "3/6 Human profile names"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase6_6.py::test_profile_display_name_can_be_saved tests/integration/test_live_phase6_6.py::test_profile_names_are_isolated
if ($LASTEXITCODE -ne 0) { throw "Profile tests failed." }

Step "4/6 AI status and secret boundary"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase6_6.py::test_ai_status_never_returns_api_key
if ($LASTEXITCODE -ne 0) { throw "AI secret boundary test failed." }

Step "5/6 Local fallback and provider routing boundary"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase6_6.py::test_unconfigured_ai_fails_closed_but_local_commands_work
if ($LASTEXITCODE -ne 0) { throw "AI routing boundary test failed." }

Step "6/6 Final state"
Write-Host "PROFILE_NAMES=PASS PROFILE_ISOLATION=PASS AI_STATUS=PASS SECRET_BOUNDARY=PASS LOCAL_COMMANDS=PASS PROVIDER_BOUNDARY=PASS"
docker compose ps
if ($LASTEXITCODE -ne 0) { throw "docker compose ps failed." }

Write-Host ""
Write-Host "PHASE 6.6 VERIFICATION: PASS"
Write-Host "Family App: http://127.0.0.1:8000/app/"
