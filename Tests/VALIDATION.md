# 3.0 validation log
- 13 automated Python regression tests passed (receiver, loss/reordering, safe neutralization, simulated driver callback, rumble, authenticated encryption, stale challenges and sequence checks).
- Chromium controller test with mock Android native bridge passed: UDP/HTTP fallback, rumble strength and pulse-rate setting, touch feedback, repeated disconnections, adaptive tilt and compact layouts.
- Local TLS WebSocket end-to-end test passed: wrong key rejection, valid encrypted pairing, button input, rumble feedback, pause/neutralization, reconnect, browser controller and simulated Android Smart connect switching from interrupted LAN to relay. Local TLS and emulated Android origin were test-only; the test harness disabled browser local-network-access checking for its loopback relay. Production requires a trusted HTTPS endpoint.
- A synthetic 40-degree steering input produced analog steering of about 0.19 at 50% sensitivity and 0.88 at 200% sensitivity (range 180 degrees, Street profile).
- Real Tk window in a virtual display passed preview, live mirror, connection options opening, and vibration test.
- Android APK compiled, signed and verified with the existing 2.3 certificate. Embedded assets match the source.
- Not yet verified: real Android vibrator/motion sensor, Windows driver output, GTA V, Tailscale or other public-network connections, iPhone/Safari and deployed Docker/Caddy relay. These require the target devices and approved network/server access.
Run Python tests from the project folder: `python -m unittest discover -s Tests -v` after installing cryptography and websockets.
