$ErrorActionPreference = "Stop"
Write-Host "Family AI Partner - PHASE 11 GATE"
$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "Project venv not found" }

Write-Host "=== 1/7 Compile + tests ==="
& $py -m compileall -q app\domains\autonomy scripts\phase11_gate.py
if ($LASTEXITCODE -ne 0) { throw "PY_COMPILE failed" }
Write-Host "PY_COMPILE=PASS"
& $py -m pytest -q tests\unit\test_phase11_autonomy.py tests\contract\test_phase11_contract.py
if ($LASTEXITCODE -ne 0) { throw "UNIT_CONTRACT failed" }
Write-Host "UNIT_CONTRACT=PASS"

Write-Host "=== 2/7 Domain gate ==="
& $py -m scripts.phase11_gate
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
$c = docker compose exec -T postgres psql -U family_ai_app -d family_ai -Atc "SELECT count(*) FROM information_schema.tables WHERE table_schema='autonomy' AND table_name IN ('autonomy_matrix','autonomy_score_history','autonomy_decisions','autonomy_incidents','child_autonomy_profiles');"
if ($LASTEXITCODE -ne 0) { throw "DB_SCHEMA query failed" }
if ([int]$c.Trim() -lt 5) { throw "DB_SCHEMA incomplete: $c/5" }
Write-Host "DB_SCHEMA=PASS"

$matrix = docker compose exec -T postgres psql -U family_ai_app -d family_ai -Atc "SELECT domain || '=' || current_level FROM autonomy.autonomy_matrix ORDER BY domain;"
if ($LASTEXITCODE -ne 0) { throw "AUTONOMY_MATRIX query failed" }
$matrixText = ($matrix -join "`n")
foreach ($expected in @(
    "search=A3",
    "task_organization=A3",
    "calendar=A3",
    "reminders=A4",
    "purchases=A2",
    "communications=A1",
    "financial_analysis=A2",
    "financial_transaction=A0",
    "governance=A-1",
    "immutable_core=A-1"
)) {
    if ($matrixText -notmatch [regex]::Escape($expected)) { throw "AUTONOMY_MATRIX missing $expected" }
}
Write-Host "AUTONOMY_MATRIX_DB=PASS"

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

$m = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/autonomy/matrix" -TimeoutSec 10
if (($m | Where-Object { $_.domain -eq "governance" }).current_level -ne "A-1") { throw "Live governance boundary failed" }
Write-Host "LIVE_MATRIX=PASS"

$body = @{
    domain="reminders"
    action_ref="gate11-blast"
    success_count=1000
    failure_count=0
    override_count=0
    critical_failure_count=0
    risk=0.1
    reversibility=1.0
    confidence=0.99
    objects_affected=10000
    monetary_value=0
    irreversible=$false
    external_recipients=0
    actor_role="adult"
    emergency_active=$false
    policy_allows=$true
    consent_allows=$true
    risk_of_inaction=0
} | ConvertTo-Json
$d = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/autonomy/check" -ContentType "application/json" -Body $body
if ($d.effect -ne "confirm" -or -not $d.confirmation_required) { throw "Live blast radius boundary failed" }
Write-Host "LIVE_BLAST_RADIUS=PASS"

Write-Host "=== 7/7 Final ==="
Write-Host "AUTONOMY_READINESS=PASS"
Write-Host "BLAST_RADIUS=PASS"
Write-Host "ESCALATION=PASS"
Write-Host "DECAY=PASS"
Write-Host "BLOCKED_DOMAINS=PASS"
Write-Host "CHILD_AUTONOMY=PASS"
Write-Host "EMERGENCY_AUTONOMY=PASS"
Write-Host "PRE_AUTHORIZE_BOUNDARY=PASS"
Write-Host "GATE=PASS"
Write-Host "PHASE 11 VERIFICATION: PASS"
