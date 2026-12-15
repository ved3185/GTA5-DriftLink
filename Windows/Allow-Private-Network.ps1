param([string]$AppPython, [string]$BasePython)
$ErrorActionPreference = 'Stop'
try {
    $Paths = @($AppPython, $BasePython) | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Sort-Object -Unique
    foreach ($Path in $Paths) {
        foreach ($Rule in @(@{ Protocol = 'TCP'; Port = 8765 }, @{ Protocol = 'UDP'; Port = 8766 })) {
            $Name = "Driftlink Personal " + $Rule.Protocol + " " + $Path
            if (-not (Get-NetFirewallRule -DisplayName $Name -ErrorAction SilentlyContinue)) {
                $Options = @{ DisplayName = $Name; Direction = 'Inbound'; Action = 'Allow'; Profile = 'Private'; RemoteAddress = 'LocalSubnet'; Program = $Path; Protocol = $Rule.Protocol; LocalPort = $Rule.Port }
                New-NetFirewallRule @Options | Out-Null
            }
        }
    }
    Write-Host "Private network rules are ready for Driftlink."
    Write-Host "Use a trusted Wi-Fi network set to Private in Windows Settings."
} catch {
    Write-Host $_.Exception.Message
}
Read-Host 'Press Enter to close'
