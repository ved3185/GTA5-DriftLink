# Connection guide and troubleshooting

## Local Wi-Fi / USB tethering

- Both devices must share a trusted network with peer communication permitted. Use the correct IP address shown by the Windows companion. Do not mark institutional/public Wi-Fi as Private or disable Windows Firewall.
- Start the receiver before connecting. The native Android client initially pairs using TCP 8765, then attempts UDP 8766 for control updates, falling back to HTTP.
- If discovery fails, enter the PC's actual private IP and port 8765. On Windows, run ipconfig and select the adapter connected to the phone's network.
- For personal USB tethering, enable tethering on Android, find the newly created USB Ethernet IPv4 address in ipconfig, and enter it in Local Wi-Fi / USB mode.
- Test the page from Android Chrome using http://PC_ADDRESS:8765/. If Chrome cannot reach it, diagnose the route/listener/firewall first rather than reinstalling the APK. If Chrome can pair but native cannot, the Android client needs investigation.

## Tailscale

Install [Tailscale](https://tailscale.com/download) on both devices, connect to the same authorized private tailnet, and enable allowed incoming connections on the PC. Start Driftlink after connecting Tailscale. Connection options displays the detected PC VPN address; use Private VPN mode with that 100.x address and the PIN. Leave Internet relay blank unless you have a self-hosted relay.

For the 3.0.2 repair, run Repair-Tailscale.cmd with the receiver started. Approve the Windows admin prompt. The script scopes TCP 8765 and UDP 8766 to the identified Tailscale interface, current address, tailnet remote range and Driftlink Python executables. It creates Driftlink-VPN-Report.txt without the PIN or relay invite. Check its output; a rule being present is not proof of remote reachability.

Compare tailscale status and tailscale netcheck. Some institutional networks restrict peer traffic, UDP or VPNs; work with the network administrator to establish an approved connection. Do not disable managed security controls. A personal mobile hotspot or [USB Direct](USB_DIRECT.md) is a separate connection path, not a change to institutional Wi-Fi.

## Internet relay

The relay is optional and must be hosted by you on an authorized HTTPS endpoint. Follow [Relay/README.md](../Relay/README.md). Both PC and phone connect outbound using WebSockets. The PC generates a private pairing invitation containing key material in its URL fragment; do not publish it. A new receiver start generates a new invitation. Tailscale does not create this invitation; they are different modes.

## Windows startup and drivers

- ModuleNotFoundError: tkinter — run Setup-Windows.cmd again from the latest package. Use Start-Browser-Dashboard.cmd or USB Direct if the native GUI remains unavailable. Install standard Python with Tcl/Tk and IDLE.
- Driver output failure — install the official ViGEmBus driver (Xbox output) or compatible vJoy driver. Preview does not control a game. Open joy.cpl to test.
- Receiver already running — stop the old instance before launching another mode; ports 8765/8766 may already be occupied.
- Lag — prefer a stable personal wired connection, reduce excessive steering sensitivity, use adaptive smoothing. Actual RTT and sensor behavior depend on hardware.
- Vibration — ensure the native Android app and Xbox output are in use. Android hardware varies; Windows rumble test validates the route but not the game's own vibration setting.

## Known limits
No guaranteed operation on campus/work Wi-Fi. Native iOS and Bluetooth Direct are not implemented. Physical Windows driver output and GTA V gameplay were not validated in the automated test environment.
