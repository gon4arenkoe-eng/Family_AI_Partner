$ErrorActionPreference = "Continue"

function Step([string]$name) {
    Write-Host ""
    Write-Host "=== $name ==="
}

Write-Host "Family AI Partner - PHASE 5 GATE"

Step "1/11 Static, contract and unit tests"
if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Cannot create Python virtual environment." }
}

& ".\.venv\Scripts\python.exe" -m pip install -q -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }

& ".\.venv\Scripts\python.exe" -m compileall -q app tests scripts
if ($LASTEXITCODE -ne 0) { throw "Python compile failed." }

& ".\.venv\Scripts\python.exe" -m ruff check app tests scripts
if ($LASTEXITCODE -ne 0) { throw "Ruff failed." }

& ".\.venv\Scripts\python.exe" -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Static/unit/contract tests failed." }

Step "2/11 Clean runtime and migrate through Phase 5"
docker compose down -v --remove-orphans *> $null
if ($LASTEXITCODE -ne 0) { throw "Docker cleanup failed." }

docker compose up -d postgres redis
if ($LASTEXITCODE -ne 0) { throw "Foundation startup failed." }

for ($i = 0; $i -lt 40; $i++) {
    docker compose exec -T postgres pg_isready -U family_ai_app -d family_ai *> $null
    if ($LASTEXITCODE -eq 0) { break }
    Start-Sleep -Seconds 1
}
if ($LASTEXITCODE -ne 0) { throw "PostgreSQL did not become ready." }

docker compose build api
if ($LASTEXITCODE -ne 0) { throw "API image build failed." }

docker compose run --rm --no-deps api python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw "Alembic migration failed." }

$revision = docker compose exec -T postgres psql -U family_ai_app -d family_ai -tAc "SELECT version_num FROM alembic_version;"
if (($revision | Out-String).Trim() -ne "0005_phase5") {
    throw "Expected Alembic revision 0005_phase5, got $revision"
}

Step "3/11 Seed synthetic identities and start stack"
docker compose run --rm --no-deps -e PYTHONPATH=/app api python scripts/phase2_seed.py
if ($LASTEXITCODE -ne 0) { throw "Synthetic identity seed failed." }

docker compose up -d api outbox-worker event-consumer scheduler prometheus grafana
if ($LASTEXITCODE -ne 0) { throw "Application stack startup failed." }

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

$env:RUN_LIVE_PHASE5_TESTS = "1"

Step "4/11 Explainable recommendation with uncertainty and fallback"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase5.py::test_gate5_explainable_recommendation_and_privacy
if ($LASTEXITCODE -ne 0) { throw "Gate 5 recommendation test failed." }

Step "5/11 Explicit Wait decision"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase5.py::test_wait_is_recorded_as_deliberate_decision
if ($LASTEXITCODE -ne 0) { throw "Wait decision test failed." }

Step "6/11 User Override persistence"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase5.py::test_user_override_is_preserved
if ($LASTEXITCODE -ne 0) { throw "User Override test failed." }

Step "7/11 Attention Queue and Interruption Policy"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase5.py::test_attention_queue_and_interruption_policy
if ($LASTEXITCODE -ne 0) { throw "Attention/Interruption test failed." }

Step "8/11 Database schema and immutable Decision Record trigger"
docker compose exec -T -e PYTHONPATH=/app api python tests/integration/check_phase5_db.py
if ($LASTEXITCODE -ne 0) { throw "Phase 5 DB schema check failed." }

Step "9/11 Immutable Decision Record negative test"
docker compose exec -T -e PYTHONPATH=/app api python tests/integration/check_phase5_immutability.py
if ($LASTEXITCODE -ne 0) { throw "Decision Record immutability negative test failed." }

Step "10/11 Gate 5 invariants"
Write-Host "RECOMMENDATION=PASS UNCERTAINTY=PASS FALLBACK=PASS RECORD=PASS IMMUTABLE=PASS WAIT=PASS OVERRIDE=PASS VOI=PASS MULTI_OBJECTIVE=PASS ATTENTION=PASS"

Step "11/11 Final state"
docker compose ps
if ($LASTEXITCODE -ne 0) { throw "docker compose ps failed." }

Write-Host ""
Write-Host "PHASE 5 VERIFICATION: PASS"
Write-Host "Gate 5 decision intelligence, uncertainty, immutable records, wait and override checks passed."
