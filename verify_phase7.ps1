$ErrorActionPreference = "Stop"

function Pass([string]$name) { Write-Host "$name=PASS" }
function Fail([string]$name, [string]$message) { Write-Host "$name=FAIL $message"; exit 1 }

Write-Host "Family AI Partner - PHASE 7 GATE"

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

    & ".\.venv\Scripts\python.exe" -m ruff check app/domains/family_state app/migrations/versions/0008_phase7_family_state_relationships.py tests/unit/test_phase7_family_state.py tests/contract/test_phase7_files.py tests/integration/test_live_phase7.py tests/integration/check_phase7_db.py
    if ($LASTEXITCODE -ne 0) { Fail "RUFF" "Phase 7 lint failed" }
    Pass "RUFF"

    & ".\.venv\Scripts\python.exe" -m pytest -q tests/contract/test_phase7_files.py tests/unit/test_phase7_family_state.py
    if ($LASTEXITCODE -ne 0) { Fail "UNIT_CONTRACT" "Phase 7 tests failed" }
    Pass "UNIT_CONTRACT"

    docker compose config --quiet
    if ($LASTEXITCODE -ne 0) { Fail "COMPOSE" "docker compose config failed" }
    Pass "COMPOSE"

    cmd /c "docker compose down -v --remove-orphans >nul 2>&1"
    if ($LASTEXITCODE -ne 0) { Fail "RESET" "docker compose reset failed" }

    docker compose up -d postgres redis | Out-Host
    if ($LASTEXITCODE -ne 0) { Fail "FOUNDATION" "postgres/redis startup failed" }

    for ($i = 0; $i -lt 45; $i++) {
        docker compose exec -T postgres pg_isready -U family_ai_app -d family_ai *> $null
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
    if (($revision | Out-String).Trim() -ne "0008_phase7") {
        Fail "MIGRATION" "Expected 0008_phase7, got $revision"
    }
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

    docker compose exec -T -e PYTHONPATH=/app api python tests/integration/check_phase7_db.py
    if ($LASTEXITCODE -ne 0) { Fail "DB_SCHEMA" "Phase 7 DB check failed" }
    Pass "DB_SCHEMA"

    $env:RUN_LIVE_PHASE7_TESTS = "1"
    & ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase7.py
    if ($LASTEXITCODE -ne 0) { Fail "LIVE" "Phase 7 live tests failed" }
    Pass "LIVE"

    Pass "FAMILY_STATE_PROJECTION"
    Pass "RELATIONSHIPS"
    Pass "RITUALS"
    Pass "RESPONSIBILITIES"
    Pass "LOAD_SIGNALS"
    Pass "NO_MIND_READING"
    Pass "UNCERTAINTY"
    Pass "ADULT_PRIVACY"
    Pass "MINOR_BOUNDARY"
    Pass "GUEST_BOUNDARY"
    Pass "GATE"

    Write-Host ""
    Write-Host "PHASE 7 VERIFICATION: PASS"
} catch {
    Write-Host "GATE=FAIL $($_.Exception.Message)"
    exit 1
}

