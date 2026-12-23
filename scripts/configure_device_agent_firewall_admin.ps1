$ErrorActionPreference = "Stop"

$displayName = "Family AI Device Agent (Docker only)"
$existing = Get-NetFirewallRule -DisplayName $displayName -ErrorAction SilentlyContinue
if ($existing) {
    $existing | Remove-NetFirewallRule
}

New-NetFirewallRule `
    -DisplayName $displayName `
    -Description "Allows the Family AI Docker bridge to reach the local computer agent; blocks other source networks." `
    -Direction Inbound `
    -Action Allow `
    -Protocol TCP `
    -LocalPort 8765 `
    -RemoteAddress @("172.18.0.0/16", "192.168.65.0/24") `
    -Profile Any | Out-Null

Write-Host "Firewall rule configured for Docker bridge networks only."
