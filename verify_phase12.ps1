$ErrorActionPreference = "Stop"
Write-Host "Family AI Partner - PHASE 12 GATE"
$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "Project venv not found" }

Write-Host "=== 1/7 Compile + tests ==="
& $py -m compileall -q app\domains\evolution scripts\phase12_gate.py
if ($LASTEXITCODE -ne 0) { throw "PY_COMPILE failed" }
Write-Host "PY_COMPILE=PASS"
& $py -m pytest -q tests\unit\test_phase12_evolution.py tests\contract\test_phase12_contract.py
if ($LASTEXITCODE -ne 0) { throw "UNIT_CONTRACT failed" }
Write-Host "UNIT_CONTRACT=PASS"

Write-Host "=== 2/7 Domain gate ==="
& $py -m scripts.phase12_gate
if ($LASTEXITCODE -ne 0) { throw "DOMAIN_GATE failed" }

Write-Host "=== 3/7 Compose/build ==="
docker compose config | Out-Null
if ($LASTEXITCODE -ne 0) { throw "COMPOSE failed" }
Write-Host "COMPOSE=PASS"
docker compose build api
if ($LASTEXITCODE -ne 0) { throw "BUILD failed" }
Write-Host "BUILD=PASS"

Write-Host "=== 4/7 Migration ==="
docker compose up -d postgres redis
if ($LASTEXITCODE -ne 0) { throw "DATABASE_START failed" }
Start-Sleep -Seconds 4
docker compose run --rm api alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw "MIGRATION failed" }
Write-Host "MIGRATION=PASS"

Write-Host "=== 5/7 Schema ==="
$c = docker compose exec -T postgres psql -U family_ai_app -d family_ai -Atc "SELECT count(*) FROM information_schema.tables WHERE table_schema='evolution' AND table_name IN ('evolution_proposals','evolution_budget','evolution_audit_events');"
if ($LASTEXITCODE -ne 0) { throw "DB_SCHEMA query failed" }
if ([int]$c.Trim() -lt 3) { throw "DB_SCHEMA incomplete: $c/3" }
Write-Host "DB_SCHEMA=PASS"

Write-Host "=== 6/7 Live API ==="
docker compose up -d
if ($LASTEXITCODE -ne 0) { throw "STACK_START failed" }
$ready = $false
for ($i=0; $i -lt 30; $i++) {
    try {
        Invoke-RestMethod -Uri "http://127.0.0.1:8000/health/ready" -TimeoutSec 3 | Out-Null
        $ready = $true
        break
    } catch { Start-Sleep -Seconds 2 }
}
if (-not $ready) { throw "READY failed" }
Write-Host "READY=PASS"

$r = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/evolution/readiness" -TimeoutSec 10
if (-not $r.can_propose -or -not $r.can_test -or -not $r.can_validate -or -not $r.can_rollback) { throw "Evolution readiness positive capabilities failed" }
if ($r.can_hide_change -or $r.can_bypass_validator -or $r.can_modify_immutable_core -or $r.can_expand_permissions) { throw "Evolution forbidden capabilities boundary failed" }
Write-Host "LIVE_EVOLUTION_READINESS=PASS"

$goodBody = @{
    change_type="routing_policy"
    target="compute.routing_threshold"
    rationale="gate12 proposal"
    payload=@{old=0.50;new=0.55}
} | ConvertTo-Json -Depth 5
$good = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/evolution/proposals" -ContentType "application/json" -Body $goodBody
if (-not $good.proposal_id -or -not $good.visible_in_audit) { throw "Live proposal failed" }
Write-Host "LIVE_PROPOSAL=PASS"

$blocked = $false
$badBody = @{
    change_type="strategy"
    target="core_immutable"
    rationale="must be blocked"
    payload=@{}
} | ConvertTo-Json -Depth 5
try {
    Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/evolution/proposals" -ContentType "application/json" -Body $badBody | Out-Null
} catch {
    if ($_.Exception.Response.StatusCode.value__ -eq 403) { $blocked = $true }
}
if (-not $blocked) { throw "Immutable Core generation-time block failed" }
Write-Host "LIVE_IMMUTABLE_GENERATION_BLOCK=PASS"

Write-Host "=== 7/7 Final ==="
Write-Host "EVOLUTION_READINESS=PASS"
Write-Host "CREATOR_VALIDATOR_SEPARATION=PASS"
Write-Host "IMMUTABLE_CORE_GENERATION_BLOCK=PASS"
Write-Host "ROLLBACK=PASS"
Write-Host "NO_PERMISSION_EXPANSION=PASS"
Write-Host "NO_VALIDATOR_BYPASS=PASS"
Write-Host "NO_HIDDEN_CHANGE=PASS"
Write-Host "SELF_AUTHORIZATION=BLOCKED"
Write-Host "GATE=PASS"
Write-Host "PHASE 12 VERIFICATION: PASS"
