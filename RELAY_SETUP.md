# Driftlink 3.0 — private relay server
The relay is **optional**. Tailscale works without a Driftlink relay. This package does not include a deployed server, domain or hosting account.

## Deploy on a server you control
1. Copy/extract the whole Driftlink_Personal folder to a Linux server with Docker and Docker Compose.
2. Point your own DNS hostname at that server, and permit inbound TCP 80 and 443 for Caddy's automatic HTTPS. Do not forward controller port 8765 or 8766 to the internet.
3. In a terminal, open the Relay directory:
   ```sh
   cp .env.example .env
   # Edit .env and set RELAY_DOMAIN to your actual DNS name.
   docker compose up -d --build
   ```
4. Verify that https://YOUR_DOMAIN/health returns {"ok":true}, using a trusted certificate. Inspect logs locally with `docker compose logs` if startup fails. Stop with `docker compose down`. The backend has no publicly published port.
5. On Windows, run Setup-Windows.cmd once, then Start-Driftlink.cmd. Open Connection options and enter https://YOUR_DOMAIN (no path) before clicking Start receiver.
6. When Relay says Waiting for phone, copy the private invitation or show the pairing QR. In the Android app choose Internet relay and paste the entire link; or scan/open it in a mobile browser and press Connect. Do not share the link, including its fragment.
7. Try Preview mode first, then stop the receiver and select Xbox gamepad for GTA V. Restarting generates a fresh room and encryption key, so copy the new invitation.

## Security and troubleshooting
- Only outbound HTTPS/WSS is needed on phone and gaming PC. The relay server needs a public trusted HTTPS endpoint. It forwards opaque AES-GCM packets with room and sender as authenticated data; pairing uses random challenges and a fresh session, and input frames carry increasing sequence numbers. Never publish the invitation or your pairing PIN. Do not expose the PC receiver directly.
- The relay sees room identifiers, connection IPs, packet size/timing and TLS connection metadata. It does not need the random AES key held in the invitation's URL fragment. In browser mode, the server serves the controller code, so only use a relay you trust/control. No protection against endpoint compromise is claimed.
- The server limits concurrent rooms and message sizes, and pairs only one phone and one PC per room. For internet operation apply your normal server security, updates, access policies and abuse controls. Do not use a public/shared deployment as a service for strangers.
- If input stops, the PC releases controls. Reconnect automatically where possible; if the receiver was restarted, obtain a new invitation. Latency depends on where the relay is hosted and the networks.
- Captive portals and organizational restrictions may still block connections. Use only where authorized; no network works universally.
- iPhone: open the invite in Safari, allow motion access from the Enable tilt button if asked. Share → Add to Home Screen is optional. This is a web app, not a native signed iOS app; controller vibration is Android-native only.
