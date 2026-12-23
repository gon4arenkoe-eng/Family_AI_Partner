$ErrorActionPreference = "Stop"
$taskName = "Family AI Partner Device Agent"
foreach ($name in @($taskName, "Family AI Voice Runtime", "Family AI Partner App")) {
    $task = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
    if ($task) {
        Stop-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
        Write-Host "Removed '$name' from Windows startup."
    } else {
        Write-Host "Startup task '$name' is not installed."
    }
}
