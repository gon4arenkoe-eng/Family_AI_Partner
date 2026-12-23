$ErrorActionPreference="Stop"
$Repo=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $Repo
$Py=Join-Path $Repo ".venv-voice\Scripts\python.exe"
if(-not(Test-Path $Py)){throw ".venv-voice not found"}
& $Py -m apps.voice_runtime.runtime
exit $LASTEXITCODE
