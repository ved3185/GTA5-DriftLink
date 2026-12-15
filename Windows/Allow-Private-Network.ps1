param(
    [string]$AppPython,
    [string]$BasePython,
    [switch]$VpnOnly
)
# Scoped repair for Driftlink 3.0/3.0.1. No public Wi-Fi exceptions,
# port forwarding, firewall disablement, or changes to tailnet permissions.
$ErrorActionPreference = 'Stop'
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
if (-not $isAdmin) {
    try {
        $arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '"'
        if ($VpnOnly) { $arguments += ' -VpnOnly' }
        if ($AppPython) { $arguments += ' -AppPython "' + $AppPython + '"' }
        if ($BasePython) { $arguments += ' -BasePython "' + $BasePython + '"' }
        Start-Process -FilePath 'powershell.exe' -ArgumentList $arguments -Verb RunAs -Wait
    } catch {
        Write-Host 'Administrator approval is required to update the Driftlink firewall rules.'
        Read-Host 'Press Enter to close'
    }
    exit
}

$Report = New-Object 'System.Collections.Generic.List[string]'
function Report([string]$Message) {
    Write-Host $Message
    $Report.Add($Message)
}

function Read-LocalHttp([string]$Url) {
    # Bypass Windows proxy settings only for local diagnostic requests.
    $request = [System.Net.HttpWebRequest]::Create($Url)
    $request.Proxy = $null
    $request.Timeout = 2500
    $request.ReadWriteTimeout = 2500
    $request.AllowAutoRedirect = $false
    $response = $request.GetResponse()
    try {
        $reader = New-Object System.IO.StreamReader($response.GetResponseStream())
        try { return $reader.ReadToEnd() }
        finally { $reader.Dispose() }
    } finally { $response.Dispose() }
}

function Add-ScopedRule([string]$Label, [string]$Program, [string]$Protocol,
                        [int]$Port, [string]$Profile, [string]$Remote,
                        [string]$Local, [string]$Alias) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes("$Label|$Program|$Protocol|$Port|$Local|$Alias")
        $id = ([BitConverter]::ToString($sha.ComputeHash($bytes))).Replace('-', '').Substring(0,20)
    } finally { $sha.Dispose() }
    $name = 'DriftlinkRepair-' + $id
    $options = @{
        Name = $name
        PolicyStore = 'PersistentStore'
        Direction = 'Inbound'
        Action = 'Allow'
        Enabled = 'True'
        Profile = $Profile
        RemoteAddress = $Remote
        LocalAddress = $Local
        Program = $Program
        Protocol = $Protocol
        LocalPort = $Port
        EdgeTraversalPolicy = 'Block'
    }
    if ($Alias) { $options.InterfaceAlias = $Alias }
    $existing = Get-NetFirewallRule -Name $name -PolicyStore PersistentStore -ErrorAction SilentlyContinue
    if ($existing) {
        Set-NetFirewallRule @options | Out-Null
    } else {
        $options.DisplayName = "Driftlink $Label $Protocol $Port ($id)"
        New-NetFirewallRule @options | Out-Null
    }
    $effective = Get-NetFirewallRule -Name $name -PolicyStore ActiveStore -ErrorAction SilentlyContinue
    if ($effective -and $effective.Enabled -eq 'True' -and $effective.Action -eq 'Allow') {
        Report "OK: $Label $Protocol $Port (allow rule present in active policy)."
    } else {
        Report "WARNING: $Label $Protocol $Port was saved but is not active. Check organization-managed firewall policy."
    }
}

function Get-DriftlinkState {
    try {
        $data = Read-LocalHttp 'http://127.0.0.1:8765/status' | ConvertFrom-Json
        if ($null -eq $data.urls -or $null -eq $data.pin -or $null -eq $data.output) {
            Report 'WARNING: Port 8765 is responding, but it is not a recognized Driftlink receiver.'
            return $null
        }
        Report "OK: Driftlink receiver is responding on localhost (output: $($data.output))."
        return $data
    } catch {
        Report 'WARNING: Driftlink receiver is not responding at http://127.0.0.1:8765/status.'
        Report 'Start Driftlink and select Start receiver, then rerun this repair.'
        return $null
    }
}

function Main {
    Report '=== Driftlink private network repair ==='
    Report 'Windows Firewall will remain enabled. Only Driftlink ports on the verified network will be allowed.'
    if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'companion.py') -PathType Leaf)) {
        throw 'Place these files inside Driftlink_Personal\Windows, next to companion.py and Start-Driftlink.cmd.'
    }
    if (-not $AppPython) { $AppPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe' }
    if (-not (Test-Path -LiteralPath $AppPython -PathType Leaf)) {
        throw 'Driftlink Python environment is missing. Run Setup-Windows.cmd first.'
    }
    $AppPython = (Resolve-Path -LiteralPath $AppPython).ProviderPath
    if (-not $BasePython) {
        $baseResult = & $AppPython -c 'import sys; print(sys._base_executable)' 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $baseResult) { throw 'Driftlink Python could not start. Run Setup-Windows.cmd again.' }
        $BasePython = ([string]($baseResult | Select-Object -Last 1)).Trim()
    }
    $paths = @($AppPython, $BasePython) | Where-Object {
        $_ -and (Test-Path -LiteralPath $_ -PathType Leaf)
    } | ForEach-Object { (Resolve-Path -LiteralPath $_).ProviderPath } | Sort-Object -Unique
    if (-not $paths) { throw 'No usable Driftlink Python executable was found.' }
    Report 'OK: Driftlink Python environment found.'
    $state = Get-DriftlinkState

    if (-not $VpnOnly) {
        foreach ($program in $paths) {
            Add-ScopedRule 'LAN' $program 'TCP' 8765 'Private' 'LocalSubnet' 'Any' ''
            Add-ScopedRule 'LAN' $program 'UDP' 8766 'Private' 'LocalSubnet' 'Any' ''
        }
    }

    $cli = Get-Command tailscale.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $tail = if ($cli) { $cli.Source } else { Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe' }
    if (-not (Test-Path -LiteralPath $tail -PathType Leaf)) {
        Report 'Tailscale is not installed. LAN rules (if requested) are unaffected.'
        return
    }
    $ipResult = & $tail ip -4 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $ipResult) { throw 'Tailscale is not connected. Open Tailscale and connect first.' }
    $vpnIP = ([string]($ipResult | Select-Object -First 1)).Trim()
    if ($vpnIP -notmatch '^100\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\.(\d{1,3})\.(\d{1,3})$') {
        throw 'Tailscale did not return a valid private IPv4 address. No VPN rule was opened.'
    }
    $parsed = $null
    if (-not [Net.IPAddress]::TryParse($vpnIP, [ref]$parsed)) { throw 'Invalid Tailscale address.' }
    Report "Tailscale PC address: $vpnIP"
    try {
        $tailStatus = & $tail status --json 2>$null | ConvertFrom-Json
        if ($LASTEXITCODE -eq 0 -and $tailStatus) {
            Report "Tailscale state: $($tailStatus.BackendState)"
            $online = @($tailStatus.Peer.PSObject.Properties | Where-Object { $_.Value.Online -eq $true }).Count
            Report "Other online devices visible in tailnet: $online"
            if ($online -eq 0) { Report 'Check the phone is connected to the SAME tailnet/account.' }
        }
    } catch {
        Report 'Could not read Tailscale status. Check that Tailscale says Connected on both devices.'
    }
    if ($tailStatus -and $tailStatus.BackendState -and $tailStatus.BackendState -ne 'Running') {
        throw "Tailscale state is $($tailStatus.BackendState), not Running. Connect Tailscale and retry."
    }

    # Do not guess adapter names or rely on Get-NetAdapter hiding virtual adapters.
    # Resolve the real interface using the address reported by the official CLI.
    $interfaces = @(Get-NetIPAddress -AddressFamily IPv4 -IPAddress $vpnIP -ErrorAction SilentlyContinue)
    if ($interfaces.Count -ne 1 -or -not $interfaces[0].InterfaceAlias) {
        throw 'The Tailscale address is not uniquely assigned to a Windows interface. Reconnect Tailscale and retry. No VPN rule was opened.'
    }
    $alias = [string]$interfaces[0].InterfaceAlias
    if ($alias -match '[*?\[\]]') { throw 'Unexpected Tailscale interface alias; repair stopped without opening a VPN rule.' }
    Report "OK: Verified Tailscale interface: $alias"
    foreach ($program in $paths) {
        Add-ScopedRule 'VPN' $program 'TCP' 8765 'Any' '100.64.0.0/10' $vpnIP $alias
        Add-ScopedRule 'VPN' $program 'UDP' 8766 'Any' '100.64.0.0/10' $vpnIP $alias
    }
    if ($state) {
        if ($state.tailscale_ip -ne $vpnIP) {
            Report 'WARNING: Receiver cached a different VPN IP. Restart the receiver while Tailscale is connected.'
        }
        try {
            $body = Read-LocalHttp ("http://${vpnIP}:8765/")
            if ($body -match 'Driftlink') { Report 'OK: Receiver answered on the Tailscale IP from this PC.' }
            else { Report 'WARNING: Unexpected service response on the VPN address.' }
        } catch {
            Report 'WARNING: Receiver did not answer on the Tailscale IP from this PC. Restart the receiver and try the phone browser test.'
        }
    }
    Report ''
    Report 'NEXT: right-click Tailscale in the Windows tray and ensure Allow incoming connections is checked.'
    Report 'On your phone, turn Tailscale on and open this in Chrome:'
    Report "http://${vpnIP}:8765/"
    Report 'If the controller page opens, use Private VPN mode in Android with the same address and the PC pairing code.'
    Report 'If the browser works but the Android app says PC unavailable, the Android client needs investigation.'
    Report 'If the browser cannot connect, the remaining issue is likely tailnet permissions, network connectivity, or Windows policy.'
    Report 'This local check is not a substitute for a phone-to-PC connectivity test.'
}

try { Main } catch { Report ("ERROR: " + $_.Exception.Message) }
finally {
    $file = Join-Path $PSScriptRoot 'Driftlink-VPN-Report.txt'
    try { $Report | Set-Content -LiteralPath $file -Encoding UTF8 }
    catch {
        $file = Join-Path $env:TEMP 'Driftlink-VPN-Report.txt'
        $Report | Set-Content -LiteralPath $file -Encoding UTF8
    }
    Write-Host "Report saved: $file"
    Write-Host 'The report does not include your pairing PIN, relay invitation or account credentials.'
    Read-Host 'Press Enter to close'
}
