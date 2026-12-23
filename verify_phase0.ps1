$ErrorActionPreference = "Stop"

Write-Host "=== Family AI Partner: Phase 0 verification ==="

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python not found in PATH."
}

if (-not (Test-Path ".venv")) {
    Write-Host "[1/6] Creating virtual environment..."
    python -m venv .venv
} else {
    Write-Host "[1/6] Virtual environment already exists."
}

$Python = Join-Path (Resolve-Path ".venv") "Scripts\python.exe"

Write-Host "[2/6] Installing verification dependencies..."
& $Python -m pip install --disable-pip-version-check -q -r requirements-dev.txt

Write-Host "[3/6] Compiling Python files..."
& $Python -m compileall -q app tests
if ($LASTEXITCODE -ne 0) { throw "Python compilation failed." }

Write-Host "[4/6] Exporting JSON Schemas..."
& $Python -m app.contracts.domain.export_schemas
if ($LASTEXITCODE -ne 0) { throw "JSON Schema export failed." }

Write-Host "[5/6] Running Phase 0 tests..."
& $Python -m pytest
if ($LASTEXITCODE -ne 0) { throw "Phase 0 tests failed." }

Write-Host "[6/6] Checking forbidden tracked secret files..."
$Forbidden = @(".env", "*.pem", "*.key")
foreach ($pattern in $Forbidden) {
    $found = Get-ChildItem -Path . -Recurse -Force -File -Filter $pattern -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch "\\.venv\\" }
    if ($found) {
        throw "Forbidden secret-like file found: $($found.FullName -join ', ')"
    }
}

Write-Host ""
Write-Host "PHASE 0 VERIFICATION: PASS" -ForegroundColor Green
Write-Host "Gate 0 automated checks passed."
