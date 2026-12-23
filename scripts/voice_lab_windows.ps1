$ErrorActionPreference="Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$Py=".\.venv-voice\Scripts\python.exe"
if(-not(Test-Path $Py)){throw ".venv-voice not found"}
& $Py -m apps.voice_runtime.voice_lab --output .\voice_samples
if($LASTEXITCODE -ne 0){throw "VOICE_LAB_FAILED exit=$LASTEXITCODE"}
Write-Host "VOICE_SAMPLES_READY=$PWD\voice_samples"
