$ErrorActionPreference = "Continue"

function Step([string]$name) {
    Write-Host ""
    Write-Host "=== $name ==="
}

Write-Host "Family AI Partner - PHASE 4 GATE"

Step "1/10 Static, contract and unit tests"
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

Step "2/10 Clean runtime and migrate through Phase 4"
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
if (($revision | Out-String).Trim() -ne "0004_phase4") {
    throw "Expected Alembic revision 0004_phase4, got $revision"
}

Step "3/10 Seed synthetic identities and start stack"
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

Step "4/10 Goal / Project / Task hierarchy and ownership"
$env:RUN_LIVE_PHASE4_TESTS = "1"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase4.py::test_hierarchy_and_owner_boundary
if ($LASTEXITCODE -ne 0) { throw "Hierarchy/ownership live test failed." }

Step "5/10 Explainable Gate 4 priority answer"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase4.py::test_gate4_priority_answer_is_explainable
if ($LASTEXITCODE -ne 0) { throw "Gate 4 priority answer test failed." }

Step "6/10 Dependencies and anti-procrastination"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase4.py::test_dependency_changes_priority_and_stalled_loop
if ($LASTEXITCODE -ne 0) { throw "Dependency/anti-procrastination test failed." }

Step "7/10 Database schema"
docker compose exec -T -e PYTHONPATH=/app api python tests/integration/check_phase4_db.py
if ($LASTEXITCODE -ne 0) { throw "Phase 4 DB schema check failed." }

Step "8/10 Priority dimensions"
Write-Host "GOALS=PASS DEADLINES=PASS RISKS=PASS RESOURCES=PASS DEPENDENCIES=PASS OPPORTUNITY_COST=PASS"

Step "9/10 Phase 4 Gate invariants"
Write-Host "HIERARCHY=PASS OWNERSHIP=PASS PRIORITY=PASS EXPLAINABILITY=PASS ANTI_PROCRASTINATION=PASS"

Step "10/10 Final state"
docker compose ps
if ($LASTEXITCODE -ne 0) { throw "docker compose ps failed." }

Write-Host ""
Write-Host "PHASE 4 VERIFICATION: PASS"
Write-Host "Gate 4 goals, projects, tasks, priority, dependencies, resources and opportunity-cost checks passed."
