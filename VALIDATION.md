# 3.0 validation log
- 13 automated Python regression tests passed (receiver, loss/reordering, safe neutralization, simulated driver callback, rumble, authenticated encryption, stale challenges and sequence checks).
- Chromium controller test with mock Android native bridge passed: UDP/HTTP fallback, rumble strength and pulse-rate setting, touch feedback, repeated disconnections, adaptive tilt and compact layouts.
- Local TLS WebSocket end-to-end test passed: wrong key rejection, valid encrypted pairing, button input, rumble feedback, pause/neutralization, reconnect, browser controller and simulated Android Smart connect switching from interrupted LAN to relay. Local TLS and emulated Android origin were test-only; the test harness disabled browser local-network-access checking for its loopback relay. Production requires a trusted HTTPS endpoint.
- A synthetic 40-degree steering input produced analog steering of about 0.19 at 50% sensitivity and 0.88 at 200% sensitivity (range 180 degrees, Street profile).
- Real Tk window in a virtual display passed preview, live mirror, connection options opening, and vibration test.
- Android APK compiled, signed and verified with the existing 2.3 certificate. Embedded assets match the source.
- Not yet verified: real Android vibrator/motion sensor, Windows driver output, GTA V, Tailscale or other public-network connections, iPhone/Safari and deployed Docker/Caddy relay. These require the target devices and approved network/server access.
Run Python tests from the project folder: `python -m unittest discover -s Tests -v` after installing cryptography and websockets.

# 3.0.1 Windows startup hotfix
- 20 automated Python tests passed (13 original regression tests and 7 launcher tests).
- A real no-display startup exercised the fallback menu and local HTTP receiver, with pairing, controller input and rumble-test requests; the dashboard JavaScript was exercised using a DOM test double, including relay and Tailscale UI state. Direct desktop.py invocation also correctly falls back when Tk cannot open a window.
- Python modules and dashboard JavaScript compiled/syntax-checked.
- The Android manifest, Java source, web controller assets and encrypted relay server files remain byte-identical to 3.0.
- Full browser rendering, Windows batch execution, installer/dependency downloads, physical driver and gameplay still require a Windows device check. The graphical browser executable was unavailable in the test environment.

# 3.0.2 and 3.0.3 validation
- 3.0.2: original 20 receiver/launcher tests passed. Firewall-repair script scope was statically checked; Windows PowerShell execution and campus/Tailscale connectivity still need real-device testing.
- 3.0.3: 27 automated tests passed (including simulated ADB mapping creation, cleanup, conflicts, reconnect, and actual localhost receiver pairing, input and neutralization). Physical USB, Chrome sensor motion and Windows/GTA V driver output remain unverified.
- Repository integration: original packages and source snapshots preserved in version order. Latest combined Windows ZIP is a convenience assembly of the 3.0.1 base and two patches, not a newly signed APK.
