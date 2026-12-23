$ErrorActionPreference = "Continue"

function Step([string]$Text) {
    Write-Host ""
    Write-Host ("=== " + $Text + " ===") -ForegroundColor Cyan
}

function Wait-Http([string]$Url, [int]$Seconds = 90) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    do {
        try {
            $r = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 3
            if ($r.StatusCode -ge 200 -and $r.StatusCode -lt 500) {
                return $r
            }
        }
        catch {
        }

        Start-Sleep -Seconds 2
    }
    while ((Get-Date) -lt $deadline)

    throw ("Timeout waiting for " + $Url)
}

function Exec-PostgresScalar([string]$Sql) {
    $result = docker compose exec -T postgres psql `
        -U family_ai_app `
        -d family_ai `
        -tAc $Sql

    if ($LASTEXITCODE -ne 0) {
        throw ("PostgreSQL command failed: " + $Sql)
    }

    return (($result | Out-String).Trim())
}

Write-Host "Family AI Partner - PHASE 1 GATE"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python not found in PATH."
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker CLI not found. Install and start Docker Desktop."
}

docker info *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Docker engine is not running. Start Docker Desktop."
}

Step "1/12 Python environment and static tests"

if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

$Python = Join-Path (Resolve-Path ".venv") "Scripts\python.exe"

& $Python -m pip install --disable-pip-version-check -q -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) {
    throw "Dependency installation failed."
}

& $Python -m compileall -q app tests
if ($LASTEXITCODE -ne 0) {
    throw "Python compile failed."
}

& $Python -m ruff check app tests
if ($LASTEXITCODE -ne 0) {
    throw "Ruff failed."
}

& $Python -m pytest -q
if ($LASTEXITCODE -ne 0) {
    throw "Static/unit tests failed."
}

Step "2/12 Reset and start Docker foundation"

docker compose down -v --remove-orphans *> $null
docker compose up -d postgres redis

if ($LASTEXITCODE -ne 0) {
    throw "Postgres/Redis startup failed."
}

$deadline = (Get-Date).AddSeconds(90)
$pg = $false
$rd = $false

do {
    docker compose exec -T postgres pg_isready `
        -U family_ai_app `
        -d family_ai *> $null
    $pg = ($LASTEXITCODE -eq 0)

    docker compose exec -T redis redis-cli ping *> $null
    $rd = ($LASTEXITCODE -eq 0)

    if ($pg -and $rd) {
        break
    }

    Start-Sleep -Seconds 2
}
while ((Get-Date) -lt $deadline)

if (-not ($pg -and $rd)) {
    throw "Postgres/Redis health timeout."
}

Step "3/12 Build runtime image, Alembic migration and pgvector"

docker compose build api
if ($LASTEXITCODE -ne 0) {
    throw "API image build failed."
}

docker compose run --rm --no-deps api python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) {
    throw "Alembic migration failed inside Linux runtime container."
}

$vector = Exec-PostgresScalar `
    "SELECT extname FROM pg_extension WHERE extname = 'vector';"

if ($vector -ne "vector") {
    throw "pgvector extension not enabled."
}

$markerSql = "INSERT INTO platform.system_versions (id, component, version, changelog) VALUES (gen_random_uuid(), 'foundation', '1.0.0', 'Phase 1 Gate') ON CONFLICT DO NOTHING;"

docker compose exec -T postgres psql `
    -U family_ai_app `
    -d family_ai `
    -c $markerSql *> $null

if ($LASTEXITCODE -ne 0) {
    throw "Cannot write system_versions marker."
}

Step "4/12 Start app/workers/observability"

docker compose up -d api outbox-worker event-consumer scheduler prometheus grafana
if ($LASTEXITCODE -ne 0) {
    throw "Application stack startup failed."
}

Wait-Http "http://localhost:8000/health/live" 120 | Out-Null

$ready = Wait-Http "http://localhost:8000/health/ready" 120
$readyJson = $ready.Content | ConvertFrom-Json

if ($readyJson.status -ne "ready") {
    throw "Readiness check is not ready."
}

Step "5/12 Live API and correlation ID"

$cid = [guid]::NewGuid().ToString()

$live = Invoke-WebRequest `
    -UseBasicParsing `
    -Uri "http://localhost:8000/health/live" `
    -Headers @{"X-Correlation-ID" = $cid}

if ($live.Headers["X-Correlation-ID"] -ne $cid) {
    throw "Correlation ID was not preserved."
}

$env:RUN_LIVE_PHASE1_TESTS = "1"

& $Python -m pytest -q tests/integration/test_live_foundation.py
if ($LASTEXITCODE -ne 0) {
    throw "Live integration tests failed."
}

Step "6/12 Idempotency and Transactional Outbox"

$key = "gate1-" + [guid]::NewGuid().ToString()
$effect = "effect-" + [guid]::NewGuid().ToString()

$headers = @{
    "Idempotency-Key" = $key
    "Content-Type" = "application/json"
}

$body = @{
    effect_key = $effect
    value = "phase1"
} | ConvertTo-Json -Compress

$r1 = Invoke-RestMethod `
    -Method Post `
    -Uri "http://localhost:8000/api/v1/platform/ping" `
    -Headers $headers `
    -Body $body

$r2 = Invoke-RestMethod `
    -Method Post `
    -Uri "http://localhost:8000/api/v1/platform/ping" `
    -Headers $headers `
    -Body $body

if ($r1.data.effect_key -ne $r2.data.effect_key) {
    throw "Idempotent replay returned inconsistent response."
}

$effectSql = "SELECT count(*) FROM platform.platform_effects WHERE effect_key = '$effect';"
$effectCount = Exec-PostgresScalar $effectSql

if ([int]$effectCount -ne 1) {
    throw "Duplicate business effect detected."
}

$outboxSql = "SELECT count(*) FROM platform.events_outbox WHERE payload->>'effect_key' = '$effect';"
$outboxCount = Exec-PostgresScalar $outboxSql

if ([int]$outboxCount -ne 1) {
    throw "Transactional Outbox did not create exactly one event."
}

Step "7/12 Worker failure/recovery and queue persistence"

docker compose stop outbox-worker *> $null

$recoverKey = "gate1-recovery-" + [guid]::NewGuid().ToString()
$recoverEffect = "recovery-" + [guid]::NewGuid().ToString()

$recoverHeaders = @{
    "Idempotency-Key" = $recoverKey
    "Content-Type" = "application/json"
}

$recoverBody = @{
    effect_key = $recoverEffect
    value = "survive-worker-loss"
} | ConvertTo-Json -Compress

Invoke-RestMethod `
    -Method Post `
    -Uri "http://localhost:8000/api/v1/platform/ping" `
    -Headers $recoverHeaders `
    -Body $recoverBody | Out-Null

$pendingSql = "SELECT count(*) FROM platform.events_outbox WHERE payload->>'effect_key' = '$recoverEffect' AND status = 'pending';"
$pendingBefore = Exec-PostgresScalar $pendingSql

if ([int]$pendingBefore -ne 1) {
    throw "Pending outbox event was not preserved while worker was stopped."
}

docker compose start outbox-worker *> $null

$deadline = (Get-Date).AddSeconds(60)
$published = "0"

do {
    $publishedSql = "SELECT count(*) FROM platform.events_outbox WHERE payload->>'effect_key' = '$recoverEffect' AND status = 'published';"
    $published = Exec-PostgresScalar $publishedSql

    if ([int]$published -eq 1) {
        break
    }

    Start-Sleep -Seconds 2
}
while ((Get-Date) -lt $deadline)

if ([int]$published -ne 1) {
    throw "Worker did not recover pending outbox event."
}

$streamLen = docker compose exec -T redis redis-cli XLEN family-ai-events
if ($LASTEXITCODE -ne 0) {
    throw "Redis XLEN failed."
}

$streamLen = (($streamLen | Out-String).Trim())

if ([int]$streamLen -lt 1) {
    throw "Redis Stream did not retain published events."
}

Step "8/12 At-least-once duplicate-effect protection"

$eventId = [guid]::NewGuid().ToString()

docker compose exec -T -e PYTHONPATH=/app api python `
    tests/integration/check_duplicate_consumer.py `
    $eventId `
    $effect

if ($LASTEXITCODE -ne 0) {
    throw "Duplicate consumer idempotency test failed."
}

Step "9/12 Retry / timeout / circuit breaker"

& $Python -m pytest -q tests/unit/test_resilience.py
if ($LASTEXITCODE -ne 0) {
    throw "Resilience tests failed."
}

Step "10/12 Prometheus and Grafana"

$metrics = Wait-Http "http://localhost:8000/metrics" 60

if ($metrics.Content -notmatch "family_ai_http_requests_total") {
    throw "API metrics missing."
}

Wait-Http "http://localhost:9090/-/ready" 90 | Out-Null
Wait-Http "http://localhost:3000/api/health" 120 | Out-Null

$targetsDeadline = (Get-Date).AddSeconds(60)
$up = 0

do {
    try {
        $targets = Invoke-RestMethod `
            -Uri "http://localhost:9090/api/v1/targets" `
            -TimeoutSec 5

        $up = @(
            $targets.data.activeTargets |
            Where-Object { $_.health -eq "up" }
        ).Count
    }
    catch {
        $up = 0
    }

    if ($up -ge 1) {
        break
    }

    Start-Sleep -Seconds 2
}
while ((Get-Date) -lt $targetsDeadline)

if ($up -lt 1) {
    throw "Prometheus has no healthy scrape target."
}

Step "11/12 Actual PostgreSQL backup and restore"

& ".\scripts\backup_postgres.ps1" `
    -Output ".\tmp\phase1-backup.dump"

if ($LASTEXITCODE -ne 0) {
    throw "Backup failed."
}

& ".\scripts\restore_test.ps1" `
    -BackupPath ".\tmp\phase1-backup.dump"

if ($LASTEXITCODE -ne 0) {
    throw "Restore test failed."
}

$restoreSql = "SELECT count(*) FROM platform.system_versions WHERE component = 'foundation';"

$restoreCheck = docker compose exec `
    -T postgres `
    psql `
    -U family_ai_app `
    -d family_ai_restore_test `
    -tAc $restoreSql

if ($LASTEXITCODE -ne 0) {
    throw "Restore verification query failed."
}

$restoreCheck = (($restoreCheck | Out-String).Trim())

if ([int]$restoreCheck -lt 1) {
    throw "Restored DB does not contain expected foundation marker."
}

Step "12/12 Final state"

docker compose ps
if ($LASTEXITCODE -ne 0) {
    throw "Docker compose state unavailable."
}

Write-Host ""
Write-Host "PHASE 1 VERIFICATION: PASS" -ForegroundColor Green
Write-Host "Gate 1 automated and infrastructure checks passed." -ForegroundColor Green
Write-Host ""
Write-Host "Grafana: http://localhost:3000"
Write-Host "Prometheus: http://localhost:9090"
Write-Host "API: http://localhost:8000"
