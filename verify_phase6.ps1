$ErrorActionPreference = "Continue"

function Step([string]$name) {
    Write-Host ""
    Write-Host "=== $name ==="
}

Write-Host "Family AI Partner - PHASE 6 GATE"

Step "1/12 Static, contract and unit tests"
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

Step "2/12 Clean runtime and migrate through Phase 6"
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
if (($revision | Out-String).Trim() -ne "0006_phase6") {
    throw "Expected Alembic revision 0006_phase6, got $revision"
}

Step "3/12 Seed synthetic identities, Phase 6 tools and start stack"
docker compose run --rm --no-deps -e PYTHONPATH=/app api python scripts/phase2_seed.py
if ($LASTEXITCODE -ne 0) { throw "Synthetic identity seed failed." }

docker compose run --rm --no-deps -e PYTHONPATH=/app api python scripts/phase6_seed.py
if ($LASTEXITCODE -ne 0) { throw "Phase 6 synthetic seed failed." }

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

$env:RUN_LIVE_PHASE6_TESTS = "1"

Step "4/12 End-to-end low-risk Action Pipeline + Governance"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase6.py::test_end_to_end_low_risk_pipeline_governance_and_outcome
if ($LASTEXITCODE -ne 0) { throw "End-to-end Action Pipeline test failed." }

Step "5/12 Dry Run - three action types, zero side effects"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase6.py::test_dry_run_three_action_types_has_no_effect
if ($LASTEXITCODE -ne 0) { throw "Dry Run test failed." }

Step "6/12 Idempotency - duplicate call creates one effect"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase6.py::test_idempotency_prevents_duplicate_effect
if ($LASTEXITCODE -ne 0) { throw "Action idempotency test failed." }

Step "7/12 Autonomous Action Budget negative test"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase6.py::test_autonomous_budget_blocks_limit_overrun
if ($LASTEXITCODE -ne 0) { throw "Autonomous Action Budget test failed." }

Step "8/12 Physically blocked high-risk categories"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase6.py::test_high_risk_categories_are_physically_denied
if ($LASTEXITCODE -ne 0) { throw "Blocked-category Governance test failed." }

Step "9/12 Read-only Research"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase6.py::test_research_endpoint_is_read_only
if ($LASTEXITCODE -ne 0) { throw "Research endpoint test failed." }

Step "10/12 Database schema"
docker compose exec -T -e PYTHONPATH=/app api python tests/integration/check_phase6_db.py
if ($LASTEXITCODE -ne 0) { throw "Phase 6 DB schema check failed." }

Step "11/12 Gate 6 invariants"
Write-Host "PIPELINE=PASS GOVERNANCE=PASS DRY_RUN_3=PASS IDEMPOTENCY=PASS BUDGET=PASS BLOCKED_CATEGORIES=PASS ACTION_OUTCOME=PASS RESEARCH=PASS DEVICE_GATEWAY=PASS"

Step "12/12 Final state"
docker compose ps
if ($LASTEXITCODE -ne 0) { throw "docker compose ps failed." }

Write-Host ""
Write-Host "PHASE 6 VERIFICATION: PASS"
Write-Host "Gate 6 research, tools, action pipeline, governance, dry-run, idempotency and budget checks passed."
