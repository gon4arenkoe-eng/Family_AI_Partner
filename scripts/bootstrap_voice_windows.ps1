$ErrorActionPreference="Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
try{& py -3.12 -c "import sys; assert sys.version_info[:2]==(3,12)" | Out-Null}catch{throw "Python 3.12 required for RealtimeSTT 1.1.x"}
if(-not(Test-Path ".venv-voice\Scripts\python.exe")){& py -3.12 -m venv .venv-voice}
& .\.venv-voice\Scripts\python.exe -m pip install --upgrade pip wheel setuptools
& .\.venv-voice\Scripts\python.exe -m pip install -r .\apps\voice_runtime\requirements.txt
& .\.venv-voice\Scripts\python.exe -c "import httpx,sounddevice,vosk; print('LOW_MEMORY_VOICE_IMPORTS=PASS')"
if($LASTEXITCODE -ne 0){throw "Voice runtime dependencies failed to install."}
$modelRoot=Join-Path $env:LOCALAPPDATA "FamAI\models"
$modelPath=Join-Path $modelRoot "vosk-model-small-ru-0.22"
if(-not(Test-Path -LiteralPath (Join-Path $modelPath "am\final.mdl"))){
    New-Item -ItemType Directory -Path $modelRoot -Force | Out-Null
    $archive=Join-Path $modelRoot "vosk-model-small-ru-0.22.zip"
    Invoke-WebRequest -UseBasicParsing -Uri "https://alphacephei.com/vosk/models/vosk-model-small-ru-0.22.zip" -OutFile $archive
    Expand-Archive -LiteralPath $archive -DestinationPath $modelRoot -Force
    Remove-Item -LiteralPath $archive -Force
}
if(-not(Test-Path -LiteralPath (Join-Path $modelPath "am\final.mdl"))){throw "Vosk Russian model installation failed."}
Write-Host "LOCAL_VOSK_MODEL=$modelPath"
