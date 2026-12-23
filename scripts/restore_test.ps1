param(
    [string]$BackupPath = ".\tmp\phase1-backup.dump"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $BackupPath)) {
    throw "Backup file not found: $BackupPath"
}

docker cp $BackupPath family-ai-postgres:/tmp/phase1-backup.dump
if ($LASTEXITCODE -ne 0) {
    throw "Copying backup into PostgreSQL container failed."
}

docker exec family-ai-postgres dropdb `
    -U family_ai_app `
    --if-exists `
    family_ai_restore_test
if ($LASTEXITCODE -ne 0) {
    throw "Dropping restore test database failed."
}

docker exec family-ai-postgres createdb `
    -U family_ai_app `
    family_ai_restore_test
if ($LASTEXITCODE -ne 0) {
    throw "Creating restore test database failed."
}

docker exec family-ai-postgres pg_restore `
    -U family_ai_app `
    -d family_ai_restore_test `
    --no-owner `
    /tmp/phase1-backup.dump
if ($LASTEXITCODE -ne 0) {
    throw "PostgreSQL restore failed."
}

$result = docker exec family-ai-postgres psql `
    -U family_ai_app `
    -d family_ai_restore_test `
    -tAc "SELECT count(*) FROM platform.system_versions;"

if ($LASTEXITCODE -ne 0) {
    throw "Restore verification query failed."
}

Write-Host "Restore verification row count: $result"
