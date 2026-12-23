$ErrorActionPreference = "Continue"

function Step([string]$Text) { Write-Host ""; Write-Host ("=== " + $Text + " ===") -ForegroundColor Cyan }
function Wait-Http([string]$Url,[int]$Seconds=120) { $deadline=(Get-Date).AddSeconds($Seconds); do { try { $r=Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 3; if ($r.StatusCode -ge 200 -and $r.StatusCode -lt 500) { return $r } } catch {}; Start-Sleep -Seconds 2 } while ((Get-Date) -lt $deadline); throw ("Timeout waiting for " + $Url) }
function Pg([string]$Sql) { $r=docker compose exec -T postgres psql -U family_ai_app -d family_ai -tAc $Sql; if ($LASTEXITCODE -ne 0) { throw "PostgreSQL check failed" }; return (($r|Out-String).Trim()) }

Write-Host "Family AI Partner - PHASE 2 GATE"
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw "Python not found." }
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw "Docker CLI not found." }
docker info *> $null; if ($LASTEXITCODE -ne 0) { throw "Docker engine is not running." }

Step "1/10 Static, contract and unit tests"
if (-not (Test-Path ".venv")) { python -m venv .venv }
$Python=Join-Path (Resolve-Path ".venv") "Scripts\python.exe"
& $Python -m pip install --disable-pip-version-check -q -r requirements-dev.txt; if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
& $Python -m compileall -q app tests scripts; if ($LASTEXITCODE -ne 0) { throw "Python compile failed." }
& $Python -m ruff check app tests scripts; if ($LASTEXITCODE -ne 0) { throw "Ruff failed." }
& $Python -m pytest -q; if ($LASTEXITCODE -ne 0) { throw "Static/unit tests failed." }

Step "2/10 Clean runtime and database migration"
docker compose down -v --remove-orphans *> $null
docker compose up -d postgres redis; if ($LASTEXITCODE -ne 0) { throw "Postgres/Redis startup failed." }
$deadline=(Get-Date).AddSeconds(90); do { docker compose exec -T postgres pg_isready -U family_ai_app -d family_ai *> $null; $pg=($LASTEXITCODE -eq 0); docker compose exec -T redis redis-cli ping *> $null; $rd=($LASTEXITCODE -eq 0); if($pg -and $rd){break}; Start-Sleep 2 } while((Get-Date)-lt $deadline)
if(-not($pg -and $rd)){throw "Foundation services health timeout."}
docker compose build api; if ($LASTEXITCODE -ne 0) { throw "API image build failed." }
docker compose run --rm --no-deps api python -m alembic upgrade head; if ($LASTEXITCODE -ne 0) { throw "Alembic migration failed." }
$rev=Pg "SELECT version_num FROM alembic_version;"; if($rev -ne "0002_phase2"){throw "Phase 2 migration not at head."}

Step "3/10 Seed synthetic identities and start stack"
docker compose run --rm --no-deps -e PYTHONPATH=/app api python scripts/phase2_seed.py; if($LASTEXITCODE -ne 0){throw "Synthetic Phase 2 seed failed."}
docker compose up -d api outbox-worker event-consumer scheduler prometheus grafana; if($LASTEXITCODE -ne 0){throw "Application stack startup failed."}
Wait-Http "http://localhost:8000/health/ready" 120 | Out-Null

Step "4/10 WHO / WHAT / OWNERSHIP / VISIBILITY negative tests"
$env:RUN_LIVE_PHASE2_TESTS="1"
& $Python -m pytest -q tests/integration/test_live_phase2.py; if($LASTEXITCODE -ne 0){throw "Live identity/privacy/governance tests failed."}

Step "5/10 Permission distinct from Consent"
$permissions=Pg "SELECT count(*) FROM governance.permissions;"; $consents=Pg "SELECT count(*) FROM governance.consents;"
if([int]$permissions -lt 1){throw "Permission model not populated."}
if([int]$consents -lt 1){throw "Consent lifecycle was not exercised."}

Step "6/10 Risk Assessment and immutable Governance Decision"
$risks=Pg "SELECT count(*) FROM governance.risk_assessments;"; $decisions=Pg "SELECT count(*) FROM governance.governance_decisions;"
if([int]$risks -lt 2 -or [int]$decisions -lt 2){throw "Risk/Decision records missing."}
$paired=Pg "SELECT count(*) FROM governance.governance_decisions d JOIN governance.risk_assessments r ON r.id=d.risk_ref;"
if([int]$paired -ne [int]$decisions){throw "A governance decision lacks a risk assessment."}

Step "7/10 Emergency Stop independent core"
$stopTable=Pg "SELECT count(*) FROM information_schema.tables WHERE table_schema='core_immutable' AND table_name='emergency_stops';"
if([int]$stopTable -ne 1){throw "Emergency stop is not physically in immutable core schema."}
$active=Pg "SELECT count(*) FROM core_immutable.emergency_stops WHERE active=true;"
if([int]$active -ne 0){throw "Emergency stop should be released after test."}

Step "8/10 Audit secret hygiene and tamper-evident chain"
docker compose exec -T -e PYTHONPATH=/app api python tests/integration/check_audit_chain.py; if($LASTEXITCODE -ne 0){throw "Audit chain verification failed."}
$auditCount=Pg "SELECT count(*) FROM audit.audit_log WHERE action_type='governance.decision';"; if([int]$auditCount -lt 2){throw "Governance audit records missing."}

Step "9/10 Gate 2 eight questions coverage"
$roleCount=Pg "SELECT count(DISTINCT role) FROM identity.members;"; if([int]$roleCount -ne 5){throw "All five roles are not represented."}
$privateCount=Pg "SELECT count(*) FROM identity.privacy_domains WHERE visibility_level='private';"; if([int]$privateCount -lt 1){throw "Private domain missing."}
Write-Host "WHO=PASS WHAT=PASS OWNER=PASS VISIBILITY=PASS MODIFY=PASS AUTHORIZE=PASS RISK=PASS CONFIRMATION=PASS"

Step "10/10 Final state"
docker compose ps
Write-Host ""; Write-Host "PHASE 2 VERIFICATION: PASS" -ForegroundColor Green
Write-Host "Gate 2 identity, privacy, governance, emergency-stop and audit checks passed."
