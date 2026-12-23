$ErrorActionPreference = "Continue"

function Step([string]$name) {
    Write-Host ""
    Write-Host "=== $name ==="
}

Write-Host "Family AI Partner - PHASE 3 GATE"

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

Step "2/10 Clean runtime and migrate through Phase 3"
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
if (($revision | Out-String).Trim() -ne "0003_phase3") {
    throw "Expected Alembic revision 0003_phase3, got $revision"
}

Step "3/10 Seed synthetic identities and start stack"
docker compose run --rm --no-deps -e PYTHONPATH=/app api python scripts/phase2_seed.py
if ($LASTEXITCODE -ne 0) { throw "Synthetic Phase 2 identity seed failed." }

docker compose up -d api outbox-worker event-consumer scheduler prometheus grafana
if ($LASTEXITCODE -ne 0) { throw "Application stack startup failed." }

for ($i = 0; $i -lt 45; $i++) {
    try {
        $ready = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health/ready" -TimeoutSec 3
        if ($ready.status -eq "ready") { break }
    } catch {}
    Start-Sleep -Seconds 1
}
if ($ready.status -ne "ready") { throw "API did not become ready." }

Step "4/10 Provenance and contradiction behavior"
$env:RUN_LIVE_PHASE3_TESTS = "1"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase3.py::test_provenance_and_contradiction_are_explicit
if ($LASTEXITCODE -ne 0) { throw "Provenance/contradiction live test failed." }

Step "5/10 Privacy-aware retrieval"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase3.py::test_privacy_aware_retrieval_blocks_other_adult_private_memory
if ($LASTEXITCODE -ne 0) { throw "Privacy-aware retrieval test failed." }

Step "6/10 Memory Budget and ranking"
& ".\.venv\Scripts\python.exe" -m pytest -q tests/integration/test_live_phase3.py::test_memory_budget_caps_context_and_keeps_high_importance
if ($LASTEXITCODE -ne 0) { throw "Memory Budget test failed." }

Step "7/10 Retention policy coverage"
docker compose exec -T -e PYTHONPATH=/app api python tests/integration/check_phase3_db.py
if ($LASTEXITCODE -ne 0) { throw "Retention/provenance DB checks failed." }

Step "8/10 pgvector index and schemas"
$vectorIndex = docker compose exec -T postgres psql -U family_ai_app -d family_ai -tAc "SELECT count(*) FROM pg_indexes WHERE schemaname='memory' AND indexname='ix_memory_embedding_hnsw';"
if (($vectorIndex | Out-String).Trim() -ne "1") { throw "Memory vector index missing." }

Step "9/10 Phase 3 Gate invariants"
Write-Host "CONTRADICTION=PASS PROVENANCE=PASS PRIVACY_RETRIEVAL=PASS MEMORY_BUDGET=PASS RETENTION=PASS"

Step "10/10 Final state"
docker compose ps
if ($LASTEXITCODE -ne 0) { throw "docker compose ps failed." }

Write-Host ""
Write-Host "PHASE 3 VERIFICATION: PASS"
Write-Host "Gate 3 memory provenance, contradiction, privacy retrieval, budget and retention checks passed."
