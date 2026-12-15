Driftlink 3.0 / 3.0.1 - Tailscale repair (Windows only)
=======================================================
This patch repairs a possible Windows firewall/adapter detection problem.
It does NOT require a new Android APK or reinstalling Python.

1. Close any previous Allow on LAN / Tailscale tool window.
2. Open the exact Windows folder where Start-Driftlink.cmd and companion.py are.
3. Copy Repair-Tailscale.cmd AND Allow-Private-Network.ps1 from this ZIP into
   that folder, replacing the old Allow-Private-Network.ps1 if prompted.
4. Connect Tailscale on your laptop and Android phone. Both must be in the
   same tailnet and allowed to communicate.
5. Start the Driftlink receiver (Preview for testing or Xbox for GTA V).
6. Double-click Repair-Tailscale.cmd and approve the UAC administrator prompt.
   The script detects the assigned Tailscale IP and its actual Windows
   network interface, and adds/re-enables scoped TCP 8765/UDP 8766 rules for
   only the Driftlink Python executables and that interface/IP. Your Windows
   Firewall stays enabled. It does not change Tailscale account settings,
   disable blocking policies, or forward ports to the public internet.
7. On the Windows Tailscale tray menu, check Allow incoming connections.
8. In Chrome on the Android phone, open the URL in the repair output.
   If the page opens, retry Private VPN mode in Driftlink, using that address
   and the current PC pairing code.
9. If still unsuccessful, share Driftlink-VPN-Report.txt from the Windows
   folder (or the temporary directory shown by the tool) and whether the
   phone browser opened the page. The report does not contain the pairing
   PIN or invitation secret.

The local checks are not a guarantee of phone connectivity. If Chrome
connects but the native app does not, the Android VPN routing needs its own
fix. If Chrome times out, the report helps narrow down the network issue.
Automated receiver tests (20/20) and static scope checks passed. The
PowerShell repair itself must be run and verified on Windows.
