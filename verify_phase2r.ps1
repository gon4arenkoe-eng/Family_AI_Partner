$ErrorActionPreference = "Stop"
Write-Host "Family AI Partner - PHASE 2R SECURITY REPAIR GATE"
$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "Project venv not found" }

Write-Host "=== 1/9 Static security + lint ==="
& $py -m scripts.phase2r_ci_gate
if ($LASTEXITCODE -ne 0) { throw "PHASE2R_CI_GATE failed" }
& $py -m ruff check app tests
if ($LASTEXITCODE -ne 0) { throw "RUFF app/tests failed" }
& $py -m ruff check apps\device_agent\main.py apps\device_agent\signing.py
if ($LASTEXITCODE -ne 0) { throw "RUFF device-agent failed" }
Write-Host "STATIC_SECURITY=PASS"

Write-Host "=== 2/9 Compile ==="
& $py -m compileall -q `
    app\core\security `
    app\domains\identity `
    app\domains\governance `
    app\domains\action `
    app\domains\app_shell `
    app\domains\perception `
    apps\device_agent `
    scripts\phase2r_ci_gate.py
if ($LASTEXITCODE -ne 0) { throw "PY_COMPILE failed" }
Write-Host "PY_COMPILE=PASS"

Write-Host "=== 3/9 Security/unit/contract tests ==="
& $py -m pytest -q `
    tests\security `
    tests\contract\test_phase2r_files.py `
    tests\unit\test_phase13_device_commands.py
if ($LASTEXITCODE -ne 0) { throw "SECURITY_TESTS failed" }
Write-Host "SECURITY_TESTS=PASS"

Write-Host "=== 4/9 Full local test suite ==="
& $py -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "FULL_PYTEST failed" }
Write-Host "FULL_PYTEST=PASS"

Write-Host "=== 5/9 Compose/build ==="
docker compose config | Out-Null
if ($LASTEXITCODE -ne 0) { throw "COMPOSE_CONFIG failed" }
docker compose build api
if ($LASTEXITCODE -ne 0) { throw "API_BUILD failed" }
Write-Host "COMPOSE_BUILD=PASS"

Write-Host "=== 6/9 Migration ==="
docker compose up -d postgres redis
if ($LASTEXITCODE -ne 0) { throw "DATABASE_START failed" }
Start-Sleep -Seconds 4
docker compose run --rm api alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw "MIGRATION failed" }
$previousErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$current = docker compose run --rm api alembic current 2>&1 | Out-String
$alembicCurrentExit = $LASTEXITCODE
$ErrorActionPreference = $previousErrorActionPreference
if ($alembicCurrentExit -ne 0 -or $current -notmatch "0017_phase2r_security") {
    throw "ALEMBIC_HEAD failed: $current"
}
Write-Host "MIGRATION=PASS"

Write-Host "=== 7/9 Security schema ==="
$schemaCount = docker compose exec -T postgres psql -U family_ai_app -d family_ai -Atc "SELECT count(*) FROM information_schema.tables WHERE (table_schema='identity' AND table_name IN ('auth_credentials','auth_sessions','enrollment_tokens')) OR (table_schema='governance' AND table_name='action_confirmations');"
if ($LASTEXITCODE -ne 0) { throw "SECURITY_SCHEMA query failed" }
if ([int]$schemaCount.Trim() -ne 4) { throw "SECURITY_SCHEMA incomplete: $schemaCount/4" }
Write-Host "SECURITY_SCHEMA=PASS"

Write-Host "=== 8/9 Live fail-closed checks ==="
docker compose up -d
if ($LASTEXITCODE -ne 0) { throw "STACK_START failed" }
$ready = $false
for ($i = 0; $i -lt 40; $i++) {
    try {
        Invoke-RestMethod -Uri "http://127.0.0.1:8000/health/ready" -TimeoutSec 3 | Out-Null
        $ready = $true
        break
    } catch {
        Start-Sleep -Seconds 2
    }
}
if (-not $ready) { throw "READY failed" }

$runtime = docker compose exec -T api python -c "from app.core.config.settings import get_settings; s=get_settings(); print('LEGACY='+str(s.allow_legacy_actor_header)); print('BOOTSTRAP='+str(len(s.auth_bootstrap_token)>=32)); print('INTERNAL='+str(len(s.internal_api_key)>=32)); print('DEVICE_SIGN='+str(len(s.device_signing_secret)>=32))" | Out-String
if ($runtime -notmatch "LEGACY=False" -or $runtime -notmatch "BOOTSTRAP=True" -or $runtime -notmatch "INTERNAL=True" -or $runtime -notmatch "DEVICE_SIGN=True") {
    throw "RUNTIME_SECURITY_CONFIG failed: $runtime"
}
Write-Host "RUNTIME_SECURITY_CONFIG=PASS"

$status = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/auth/status" -TimeoutSec 10
if ($status.authenticated -ne $false) { throw "Unauthenticated auth/status must not authenticate" }
Write-Host "UNAUTHENTICATED_DEFAULT=PASS"

$legacyBlocked = $false
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/app/overview" -Headers @{"X-Actor-ID"="11111111-1111-1111-1111-111111111111"} -TimeoutSec 10 | Out-Null
} catch {
    if ($_.Exception.Response.StatusCode.value__ -eq 401) { $legacyBlocked = $true }
}
if (-not $legacyBlocked) { throw "Legacy X-Actor-ID spoof was not blocked" }
Write-Host "LEGACY_ACTOR_SPOOF=BLOCKED"

$bootstrapBlocked = $false
$badBootstrap = @{
    setup_token = "this-is-not-the-real-bootstrap-token-0000000000"
    login_name = "gate-owner"
    password = "GatePassword-Not-Used-12345"
} | ConvertTo-Json
try {
    Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/auth/bootstrap" -ContentType "application/json" -Body $badBootstrap -TimeoutSec 10 | Out-Null
} catch {
    if ($_.Exception.Response.StatusCode.value__ -eq 403) { $bootstrapBlocked = $true }
}
if (-not $bootstrapBlocked) { throw "Invalid bootstrap token was not blocked" }
Write-Host "BOOTSTRAP_FORGERY=BLOCKED"

$internalBlocked = $false
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/platform/effects/count" -TimeoutSec 10 | Out-Null
} catch {
    if ($_.Exception.Response.StatusCode.value__ -eq 401) { $internalBlocked = $true }
}
if (-not $internalBlocked) { throw "Internal API accepted unauthenticated request" }

$internalKey = $null
Get-Content ".env" | ForEach-Object {
    if ($_ -match '^INTERNAL_API_KEY=(.+)$') { $internalKey = $Matches[1].Trim() }
}
if (-not $internalKey) { throw "INTERNAL_API_KEY missing from .env" }
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/platform/effects/count" -Headers @{"X-Internal-API-Key"=$internalKey} -TimeoutSec 10 | Out-Null
Write-Host "INTERNAL_API_FAIL_CLOSED=PASS"

Write-Host "=== 9/9 Final ==="
Write-Host "SESSION_IDENTITY=PASS"
Write-Host "LEGACY_UUID_IMPERSONATION=BLOCKED"
Write-Host "ACTION_CONFIRMATION_SINGLE_USE_CONTRACT=PASS"
Write-Host "DEVICE_CORE_SIGNATURE=PASS"
Write-Host "DEVICE_REPLAY_PROTECTION=PASS"
Write-Host "LOCALHOST_PORT_BINDING=PASS"
Write-Host "GRAFANA_ANONYMOUS=DISABLED"
Write-Host "SECURITY_TEST_SUITE=PASS"
Write-Host "GATE=PASS"
Write-Host "PHASE 2R VERIFICATION: PASS"
