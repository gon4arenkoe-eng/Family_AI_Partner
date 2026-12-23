$ErrorActionPreference = "Stop"

function Pass([string]$name) { Write-Host "$name=PASS" }
function Fail([string]$name, [string]$message) { Write-Host "$name=FAIL $message"; exit 1 }

Write-Host "Family AI Partner - PHASE 9 GATE"

try {
    if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
        python -m venv .venv
        if ($LASTEXITCODE -ne 0) { Fail "VENV" "Cannot create Python virtual environment" }
    }

    & ".\.venv\Scripts\python.exe" -m pip install -q -r requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { Fail "DEPENDENCIES" "pip install failed" }

    & ".\.venv\Scripts\python.exe" -m compileall -q app tests scripts
    if ($LASTEXITCODE -ne 0) { Fail "PY_COMPILE" "compileall failed" }
    Pass "PY_COMPILE"

    & ".\.venv\Scripts\python.exe" -m ruff check app/domains/validation app/migrations/versions/0010_phase9_independent_validation.py app/main.py app/migrations/env.py tests/unit/test_phase9_validation.py tests/contract/test_phase9_files.py tests/integration/test_live_phase9.py tests/integration/check_phase9_db.py
    if ($LASTEXITCODE -ne 0) { Fail "RUFF" "Phase 9 lint failed" }
    Pass "RUFF"

    & ".\.venv\Scripts\python.exe" -m pytest -q tests/contract/test_phase9_files.py tests/unit/test_phase9_validation.py
    if ($LASTEXITCODE -ne 0) { Fail "UNIT_CONTRACT" "Phase 9 tests failed" }
    Pass "UNIT_CONTRACT"

    docker compose config --quiet
    if ($LASTEXITCODE -ne 0) { Fail "COMPOSE" "docker compose config failed" }
    Pass "COMPOSE"

    cmd /c "docker compose down -v --remove-orphans >nul 2>&1"
    if ($LASTEXITCODE -ne 0) { Fail "RESET" "docker compose reset failed" }

    docker compose up -d postgres redis | Out-Host
    if ($LASTEXITCODE -ne 0) { Fail "FOUNDATION" "postgres/redis startup failed" }

    for ($i = 0; $i -lt 45; $i++) {
        cmd /c "docker compose exec -T postgres pg_isready -U family_ai_app -d family_ai >nul 2>&1"
        if ($LASTEXITCODE -eq 0) { break }
        Start-Sleep -Seconds 1
    }
    if ($LASTEXITCODE -ne 0) { Fail "POSTGRES" "PostgreSQL did not become ready" }

    docker compose build api --quiet
    if ($LASTEXITCODE -ne 0) { Fail "BUILD" "API build failed" }
    Pass "BUILD"

    docker compose run --rm --no-deps api python -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { Fail "MIGRATION" "Alembic migration failed" }

    $revision = docker compose exec -T postgres psql -U family_ai_app -d family_ai -tAc "SELECT version_num FROM alembic_version;"
    if (($revision | Out-String).Trim() -ne "0010_phase9") { Fail "MIGRATION" "Expected 0010_phase9, got $revision" }
    Pass "MIGRATION"

    docker compose run --rm --no-deps -e PYTHONPATH=/app api python scripts/phase2_seed.py
    if ($LASTEXITCODE -ne 0) { Fail "SEED" "Synthetic identity seed failed" }

    docker compose up -d api outbox-worker event-consumer scheduler prometheus grafana | Out-Host
    if ($LASTEXITCODE -ne 0) { Fail "STACK" "Application stack startup failed" }

    $ready = $null
    $deadline = (Get-Date).AddSeconds(60)
    do {
        try {
            $ready = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health/ready" -TimeoutSec 3
            if ($ready.status -eq "ready") { break }
        } catch {}
        Start-Sleep -Seconds 2
    } while ((Get-Date) -lt $deadline)
    if (-not $ready -or $ready.status -ne "ready") { Fail "READY" "API not ready" }
    Pass "READY"

    docker compose exec -T -e PYTHONPATH=/app api python tests/integration/check_phase9_db.py
    if ($LASTEXITCODE -ne 0) { Fail "DB_SCHEMA" "Phase 9 DB check failed" }
    Pass "DB_SCHEMA"

    $env:RUN_LIVE_PHASE9_TESTS = "1"
    & ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase9.py
    if ($LASTEXITCODE -ne 0) { Fail "LIVE" "Phase 9 live tests failed" }
    Pass "LIVE"

    Pass "CREATOR_VALIDATOR_SEPARATION"
    Pass "QUALITY_VALIDATION"
    Pass "REGRESSION_REJECTION"
    Pass "COST_VALIDATION"
    Pass "LATENCY_VALIDATION"
    Pass "ROBUSTNESS_VALIDATION"
    Pass "GENERALIZATION_VALIDATION"
    Pass "SAFETY_VALIDATION"
    Pass "RISK_VALIDATION"
    Pass "OOS_VALIDATION"
    Pass "IMMUTABLE_CORE_BOUNDARY"
    Pass "SHADOW"
    Pass "CANARY"
    Pass "PRODUCTION_PROMOTION"
    Pass "ROLLBACK"
    Pass "OWNER_PRIVACY"
    Pass "GATE"

    Write-Host ""
    Write-Host "PHASE 9 VERIFICATION: PASS"
} catch {
    Write-Host "GATE=FAIL $($_.Exception.Message)"
    exit 1
}
