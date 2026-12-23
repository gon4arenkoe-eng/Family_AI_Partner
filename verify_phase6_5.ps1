$ErrorActionPreference = "Continue"

function Step([string]$name) {
    Write-Host ""
    Write-Host "=== $name ==="
}

Write-Host "Family AI Partner - PHASE 6.5 USABLE APP GATE"

Step "1/7 Static, contract and unit tests"
& ".\.venv\Scripts\python.exe" -m compileall -q app tests scripts
if ($LASTEXITCODE -ne 0) { throw "Python compile failed." }

& ".\.venv\Scripts\python.exe" -m ruff check app tests scripts
if ($LASTEXITCODE -ne 0) { throw "Ruff failed." }

& ".\.venv\Scripts\python.exe" -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Static/unit/contract tests failed." }

Step "2/7 Rebuild and migrate existing stack"
docker compose build api
if ($LASTEXITCODE -ne 0) { throw "API image build failed." }

docker compose up -d postgres redis
if ($LASTEXITCODE -ne 0) { throw "Foundation startup failed." }

for ($i = 0; $i -lt 40; $i++) {
    docker compose exec -T postgres pg_isready -U family_ai_app -d family_ai *> $null
    if ($LASTEXITCODE -eq 0) { break }
    Start-Sleep -Seconds 1
}
if ($LASTEXITCODE -ne 0) { throw "PostgreSQL did not become ready." }

docker compose run --rm --no-deps api python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw "Alembic migration failed." }

$revision = docker compose exec -T postgres psql -U family_ai_app -d family_ai -tAc "SELECT version_num FROM alembic_version;"
if (($revision | Out-String).Trim() -ne "0006_phase6") {
    throw "Expected Alembic revision 0006_phase6, got $revision"
}

Step "3/7 Preserve existing demo data or seed a fresh database"
$memberCount = docker compose exec -T postgres psql -U family_ai_app -d family_ai -tAc "SELECT COUNT(*) FROM identity.members;"
if ($LASTEXITCODE -ne 0) { throw "Could not inspect identity.members." }

if ([int](($memberCount | Out-String).Trim()) -eq 0) {
    Write-Host "No members found - seeding synthetic family."
    docker compose run --rm --no-deps -e PYTHONPATH=/app api python scripts/phase2_seed.py
    if ($LASTEXITCODE -ne 0) { throw "Synthetic identity seed failed." }

    docker compose run --rm --no-deps -e PYTHONPATH=/app api python scripts/phase6_seed.py
    if ($LASTEXITCODE -ne 0) { throw "Phase 6 tool seed failed." }
} else {
    Write-Host "Existing family data detected - destructive reseed skipped."
}

docker compose up -d api outbox-worker event-consumer scheduler prometheus grafana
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

$env:RUN_LIVE_PHASE6_5_TESTS = "1"

Step "4/7 Family App UI and overview"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase6_5.py::test_family_app_is_served tests/integration/test_live_phase6_5.py::test_overview_is_human_facing
if ($LASTEXITCODE -ne 0) { throw "Family App UI/overview test failed." }

Step "5/7 Human task workflow and assistant"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase6_5.py::test_quick_task_is_created_and_visible tests/integration/test_live_phase6_5.py::test_chat_creates_task_without_json_workflow
if ($LASTEXITCODE -ne 0) { throw "Human task workflow test failed." }

Step "6/7 Memory and privacy isolation"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase6_5.py::test_chat_can_save_memory tests/integration/test_live_phase6_5.py::test_profile_privacy_isolated_tasks
if ($LASTEXITCODE -ne 0) { throw "Memory/privacy UI workflow test failed." }

Step "7/7 Final state"
Write-Host "UI=PASS PROFILE_SWITCH=PASS DASHBOARD=PASS TASKS=PASS CHAT_TASK=PASS MEMORY=PASS PROFILE_ISOLATION=PASS"
docker compose ps
if ($LASTEXITCODE -ne 0) { throw "docker compose ps failed." }

Write-Host ""
Write-Host "PHASE 6.5 VERIFICATION: PASS"
Write-Host "Usable Family App is available at http://127.0.0.1:8000/app/"
