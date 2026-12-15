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
    # Public profiles remain protected. Scope optional overlay rules to the
    # verified Tailscale virtual adapter and its assigned CGNAT address.
    $Adapters = Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object {
        $_.InterfaceDescription -like '*Tailscale*' -or $_.Name -eq 'Tailscale'
    }
    foreach ($Adapter in $Adapters) {
        $IPs = Get-NetIPAddress -InterfaceIndex $Adapter.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
            Where-Object { $_.IPAddress -match '^100\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\.' }
        foreach ($IP in $IPs) {
            foreach ($Path in $Paths) {
                foreach ($Rule in @(@{ Protocol = 'TCP'; Port = 8765 }, @{ Protocol = 'UDP'; Port = 8766 })) {
                    $Name = "Driftlink VPN " + $Rule.Protocol + " " + $IP.IPAddress + " " + $Path
                    if (-not (Get-NetFirewallRule -DisplayName $Name -ErrorAction SilentlyContinue)) {
                        $Options = @{ DisplayName = $Name; Direction = 'Inbound'; Action = 'Allow';
                            Profile = 'Any'; RemoteAddress = '100.64.0.0/10'; LocalAddress = $IP.IPAddress;
                            InterfaceAlias = $Adapter.Name; Program = $Path; Protocol = $Rule.Protocol; LocalPort = $Rule.Port }
                        New-NetFirewallRule @Options | Out-Null
                    }
                }
            }
        }
    }
    Write-Host "Private network and available Tailscale rules are ready for Driftlink."
    Write-Host "Use a trusted Wi-Fi network set to Private in Windows Settings."
} catch {
    Write-Host $_.Exception.Message
}
Read-Host 'Press Enter to close'
