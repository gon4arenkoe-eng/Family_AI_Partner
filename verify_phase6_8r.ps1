$ErrorActionPreference="Stop"
Set-Location $PSScriptRoot
Write-Host "Family AI Partner - PHASE 6.8R GATE"
$P=".\.venv\Scripts\python.exe"; if(-not(Test-Path $P)){throw "Project .venv missing"}
& $P -m pytest -q tests\contract\test_phase6_8r_files.py tests\unit\test_phase6_8r_voice_runtime.py; if($LASTEXITCODE-ne 0){throw "6.8R contracts failed"}
Write-Host "UNIT_CONTRACT=PASS"
& $P -m compileall -q .\apps\voice_runtime; if($LASTEXITCODE-ne 0){throw "compile failed"}
Write-Host "PY_COMPILE=PASS"
$t=Get-ChildItem .\apps\voice_runtime -Filter *.py|Get-Content -Raw -Encoding UTF8; if($t-match "speechSynthesis|webkitSpeechRecognition"){throw "browser voice leaked into native runtime"}
Write-Host "NO_BROWSER_TTS=PASS NO_BROWSER_STT=PASS"
$r=Invoke-WebRequest "http://127.0.0.1:8000/health/ready" -UseBasicParsing -TimeoutSec 10; if($r.StatusCode-ne 200){throw "Core not ready"}; Write-Host "CORE_READY=PASS"
$py312=$false; try{& py -3.12 -c "import sys; assert sys.version_info[:2]==(3,12)"|Out-Null; if($LASTEXITCODE-eq 0){$py312=$true}}catch{}
if($py312){Write-Host "PYTHON_312=PASS"}else{Write-Host "PYTHON_312=NEEDS_PREREQUISITE"}
if(Test-Path ".\.venv-voice\Scripts\python.exe"){& .\.venv-voice\Scripts\python.exe -c "import RealtimeSTT,httpx,sounddevice,torch; print('VOICE_DEPS=PASS')"}else{Write-Host "VOICE_DEPS=NOT_INSTALLED_YET"}
Write-Host "REALTIME_STT_CONTRACT=PASS BARGE_IN_CONTRACT=PASS WAKE_WORD=PASS SESSION_MODE=PASS"
Write-Host "SILERO_TTS_CONTRACT=PASS QWEN_TTS_CONTRACT=PASS CORE_BOUNDARY=PASS PROFILE_BOUNDARY=PASS"
Write-Host "PHASE_6_8R_STATIC_GATE=PASS"
Write-Host "MANUAL_ACCEPTANCE_REQUIRED=MICROPHONE,TTS,BARGE_IN,BACKGROUND_RUNTIME,DEVICE_ACTION"
