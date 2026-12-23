$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$runner = Join-Path $PSScriptRoot "run_device_agent_forever_windows.ps1"
$voiceRunner = Join-Path $PSScriptRoot "run_voice_runtime_forever_windows.ps1"
$uiRunner = Join-Path $PSScriptRoot "run_app_ui_at_logon_windows.ps1"
$powershellPath = Join-Path $env:WINDIR "System32\WindowsPowerShell\v1.0\powershell.exe"
$currentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$taskName = "Family AI Partner Device Agent"
$voicePythonPath = Join-Path $repoRoot ".venv-voice\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $voicePythonPath)) {
    throw "Native voice environment is missing. Run scripts/bootstrap_voice_windows.ps1 first."
}
& $voicePythonPath -c "import RealtimeSTT, httpx, sounddevice, torch, win32com.client" *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Native voice dependencies are incomplete. Run scripts/bootstrap_voice_windows.ps1 first."
}

$action = New-ScheduledTaskAction `
    -Execute $powershellPath `
    -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$runner`"" `
    -WorkingDirectory $repoRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $currentUser
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 5 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries
$principal = New-ScheduledTaskPrincipal -UserId $currentUser -LogonType Interactive -RunLevel Limited

Register-ScheduledTask `
    -TaskName $taskName `
    -Description "Starts and monitors the local Family AI computer agent after this user signs in." `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Principal $principal `
    -Force | Out-Null

$voiceAction = New-ScheduledTaskAction `
    -Execute $powershellPath `
    -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$voiceRunner`"" `
    -WorkingDirectory $repoRoot
Register-ScheduledTask `
    -TaskName "Family AI Voice Runtime" `
    -Description "Starts the local Fima voice assistant after sign-in; microphone audio is processed on this computer." `
    -Action $voiceAction `
    -Trigger $trigger `
    -Settings $settings `
    -Principal $principal `
    -Force | Out-Null

$uiAction = New-ScheduledTaskAction `
    -Execute $powershellPath `
    -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$uiRunner`"" `
    -WorkingDirectory $repoRoot
Register-ScheduledTask `
    -TaskName "Family AI Partner App" `
    -Description "Opens the FamAI local web app after Docker services become ready." `
    -Action $uiAction `
    -Trigger $trigger `
    -Settings $settings `
    -Principal $principal `
    -Force | Out-Null

Start-ScheduledTask -TaskName $taskName
Start-ScheduledTask -TaskName "Family AI Voice Runtime"
Start-ScheduledTask -TaskName "Family AI Partner App"
Write-Host "Installed the local app, computer agent, and Fima voice runtime for automatic startup at sign-in."
