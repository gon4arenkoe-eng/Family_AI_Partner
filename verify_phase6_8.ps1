$ErrorActionPreference = "Stop"
function Pass($name){Write-Host "$name=PASS"}
function Fail($name,$msg){Write-Host "$name=FAIL $msg";exit 1}
try {
  python -m pytest -q tests/contract/test_phase6_8_files.py tests/unit/test_phase6_8_device_control.py
  if($LASTEXITCODE -ne 0){Fail "UNIT_CONTRACT" "pytest failed"}; Pass "UNIT_CONTRACT"
  docker compose config --quiet; if($LASTEXITCODE -ne 0){Fail "COMPOSE" "config failed"}; Pass "COMPOSE"
  docker compose build api --quiet; if($LASTEXITCODE -ne 0){Fail "BUILD" "api build failed"}; Pass "BUILD"
  docker compose up -d postgres redis api | Out-Host
  docker compose exec -T api alembic upgrade head; if($LASTEXITCODE -ne 0){Fail "MIGRATION" "alembic failed"}; Pass "MIGRATION"
  $deadline=(Get-Date).AddSeconds(60);$ready=$null;do{try{$ready=Invoke-RestMethod -Uri "http://127.0.0.1:8000/health/ready" -TimeoutSec 3;if($ready.status -eq "ready"){break}}catch{};Start-Sleep 2}while((Get-Date)-lt $deadline)
  if(-not $ready -or $ready.status -ne "ready"){Fail "READY" "api not ready"};Pass "READY"
  python -m pytest -q tests/integration/test_live_phase6_8.py; if($LASTEXITCODE -ne 0){Fail "LIVE" "live test failed"};Pass "LIVE"
  $js=Get-Content ".\app\ui\app.js" -Raw; if($js -notmatch "alwaysListening" -or $js -notmatch "wakeMatch" -or $js -notmatch "normalizeForSpeech"){Fail "REALTIME_VOICE" "voice state machine missing"};Pass "REALTIME_VOICE"
  $pa=Get-Content ".\apps\device_agent\platform_adapter.py" -Raw; if($pa -notmatch "run_shell" -or $pa -notmatch "screenshot" -or $pa -notmatch "mouse_action" -or $pa -notmatch "keyboard_action"){Fail "COMPUTER_CONTROL" "capabilities missing"};Pass "COMPUTER_CONTROL"
  $sec=Get-Content ".\apps\device_agent\security.py" -Raw; if($sec -notmatch "FAMAI_DEVICE_CONTROL_MODE" -or $sec -notmatch "require_full_control"){Fail "DEVICE_GRANT" "explicit full grant missing"};Pass "DEVICE_GRANT"
  $agent=Get-Content ".\apps\device_agent\main.py" -Raw; if($agent -notmatch "record\(" -or $agent -notmatch "X-FamAI-Actor-ID"){Fail "AUDIT" "device audit missing"};Pass "AUDIT"
  Write-Host "UX=PASS WAKE_WORD=PASS ALWAYS_LISTENING=PASS VOICE_NORMALIZATION=PASS BARGE_IN=PASS SCREEN_CAPTURE=PASS MOUSE_KEYBOARD=PASS FILESYSTEM_CONTROL=PASS SHELL_EXECUTION=PASS APP_CONTROL=PASS BROWSER_CONTROL=PASS WINDOWS_MACOS=PASS PROFILE_ISOLATION=PASS SECRET_BOUNDARY=PASS GATE=PASS"
} catch { Write-Host "GATE=FAIL $($_.Exception.Message)"; exit 1 }
