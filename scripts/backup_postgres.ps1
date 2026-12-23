param(
    [string]$Output = ".\tmp\phase1-backup.dump"
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path (Split-Path $Output) | Out-Null

docker exec family-ai-postgres pg_dump `
    -U family_ai_app `
    -d family_ai `
    -Fc `
    -f /tmp/phase1-backup.dump

docker cp family-ai-postgres:/tmp/phase1-backup.dump $Output

if (-not (Test-Path $Output)) {
    throw "Backup file was not created."
}
