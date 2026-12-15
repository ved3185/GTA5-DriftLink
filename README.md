# Driftlink Personal 3.0.2 (Windows network patch)

Driftlink Personal is a two-app controller. The Android APK contains its own controls and reads the phone’s motion sensors. The Windows companion receives those controls over your local network. It has a live monitor and outputs Xbox gamepad or vJoy inputs, depending on your selection.

## Windows startup fix: missing Tkinter
**Your Android 3.0 APK is unchanged.** This Windows-only patch checks installed 64-bit Python interpreters and prefers one with a working Tkinter installation (Python 3.12 or 3.11 recommended). Run Setup-Windows.cmd again from the newly extracted folder. Start-Driftlink.cmd opens the native window when available; if Tkinter is missing it automatically opens the console menu for the browser dashboard instead. You may also use Start-Browser-Dashboard.cmd deliberately. Choose Xbox gamepad for GTA V or Preview to test without a driver, and leave the optional relay URL blank when using local Wi-Fi or Tailscale.

To restore the desktop app: Windows Settings → Apps → Installed apps → Python → Modify (or run the original Python installer and choose Modify). Enable **Tcl/Tk and IDLE**, finish the installer, and rerun setup. If the installer does not offer Modify, install a standard 64-bit Python from [python.org](https://www.python.org/downloads/windows/) with Tcl/Tk and pip enabled. You can verify Tkinter by running `py -3.12 -m tkinter` in Command Prompt, if you installed Python 3.12. A small demonstration window should appear. Do not install an unrelated package named tkinter from pip.

The browser fallback uses the same controller receiver and local-only status/dashboard. With the console menu, select **Allow private LAN / Tailscale** if required (Windows administrator approval). Start the receiver and open http://127.0.0.1:8765/desktop on your laptop if the browser does not open automatically; use the pairing code and PC address displayed there. Stop with Ctrl+C in the console. For the optional private relay, enter your own HTTPS relay address before starting; the local dashboard displays its invitation and QR. No connected-game behavior, phone assets, port or encryption protocol has changed.

## Updating from 2.2 or 2.3

Stop the old Windows receiver, extract the new ZIP, and start the companion in the new Windows folder. Install the new Android APK over **Driftlink 2.2 or 2.3** to keep the same profiles, layouts, and saved PC address. The signing identity is the same as 2.2 and 2.3. If using 2.1, the new app installs separately.

## Vibration and blue gaming interface

- Use **Xbox gamepad** output on Windows for game-driven vibration. The virtual Xbox controller forwards the game's large and small motor signals to your Android phone over UDP, HTTP or the encrypted relay. Enable rumble/controller vibration in the game if it has a setting.
- In Android **Settings → Vibration**, use **Game vibration (Xbox output)** to toggle rumble and **Vibration strength** to adjust it from 0–100%. **Light motor pulse rate** adjusts the tactile envelope from 6–30 Hz (default 18 Hz), with the actual actuator frequency determined by your phone. **Touch feedback** produces short tactile taps for buttons, pedals, shifts and steering center.
- Click **Test phone rumble** in the Windows app while connected to send a brief test through the connection. The two vibration meters show the requested motor intensities. **Test phone vibration** in the Android settings checks its local vibrator.
- Phones with a single actuator mix the two virtual motors. Amplitude-supported phones can vary intensity; other models use pulses. Vibration stops when the game sends zero, on app pause or when feedback packets disappear.
- Actual game-driven force feedback requires the virtual Xbox output driver. vJoy wheel mode supports local touch feedback and vibration testing, but does not forward vJoy force feedback.
- The phone controller, Windows monitor and optional browser dashboard now use a dark navy interface with electric-blue backlighting and active control highlights.

## Connection and tilt improvements

- Android sends latest controller snapshots over UDP on the existing discovery port (8766). It automatically uses HTTP (8765) when UDP is blocked. Trusted HTTPS connections continue using HTTP over TLS.
- A short signal interruption releases held controls on the PC after approximately 350 ms, but the authenticated pairing remains valid for up to ten minutes of inactivity. On reception, live controls resume automatically. Explicitly disconnecting, stopping the receiver or pairing another device ends the session.
- Returning to the app after a brief pause resumes an existing session when it is still available. The receiver clears held inputs while paused.
- Tilt uses higher-rate sensor sampling when hardware permits, adaptive smoothing and improved steering response. **Normal** balances responsiveness and stability. **Fast** reduces smoothing further. The steering range, reverse direction and dead zone still work the same way.
- The displayed milliseconds are locally measured round-trip times. Actual responsiveness depends on the phone, Wi-Fi and the game.

## First setup for GTA V

1. On an x64 Windows 10 or 11 laptop, extract **Driftlink_Personal_3.0.1_Windows.zip** and open **Driftlink_Personal → Windows**. Install [64-bit Python 3.12](https://www.python.org/downloads/windows/) with Tcl/Tk included.
2. Install the signed [ViGEmBus 1.22.0 driver](https://github.com/nefarius/ViGEmBus/releases/tag/v1.22.0) if needed. This requires Windows administrator approval. ViGEmBus is the retired driver used for Xbox output.
3. Run **Setup-Windows.cmd** once. After it finishes, run **Start-Driftlink.cmd**. Select **Xbox gamepad**, then click **Start receiver**.
4. On Android 8 or later, download **Driftlink_Personal_3.0_Android.apk** onto your phone and open the file to install it. If Android asks, allow app installs from the browser or file manager you used. Open **Driftlink Personal** once installed.
5. On your own Wi-Fi, tap **Find my PC** on Android. Choose your laptop by name and enter the eight-digit code shown in the Windows app. You can also paste the **Manual address** from the PC app. The Android app opens locally even before the connection is available.
6. Use **Gamepad**. Press **A** or move a stick. Confirm the Windows monitor reacts, then click **Windows controller test** and check the virtual Xbox controller. Open GTA V Story Mode and test walking, camera, and driving.

**Preview** on the PC tests pairing and displays inputs without a driver. It does not send controller input to the game. GTA V and other Windows games have not been tested on physical Windows hardware for this build.

## Public networks: Tailscale (recommended first)

1. Install [Tailscale](https://tailscale.com/download) on your personal Windows laptop and Android phone. Sign in to the same private tailnet. Connect Tailscale on both devices and allow them to communicate in your tailnet policy. An exit node is not required.
2. Run the new Windows setup, then **Start-Driftlink.cmd**. Start the receiver after Tailscale is connected. Select **Connection options → Allow on LAN / Tailscale** if Windows blocks inbound traffic (admin approval). This allows the Driftlink ports on the verified Tailscale adapter and private LAN, not on the whole public Wi-Fi.
3. In **Connection options**, copy the detected Tailscale address (usually 100.x.x.x). On Android open Driftlink, tap **Connect**, choose **Private VPN**, enter the Windows address with port 8765, enter the PC pairing PIN, and connect.
4. Driftlink tries UDP for responsive input and falls back to HTTP if necessary; Tailscale encrypts the network transport. The devices may be on distinct networks.

Use Tailscale only where your college or workplace allows VPNs and gaming. Internet access, captive portals, VPN policies and network filtering may prevent this from working. Do not disable the firewall or mark public networks Private. Actual Tailscale and Windows connectivity need a device test.

## Built-in encrypted internet relay

The ZIP includes **Relay/** with the self-hostable server, HTTPS reverse proxy and deployment guide. See [Relay/README.md](Relay/README.md). No public server is deployed by this release. When you own or have permission to use an internet-accessible HTTPS domain/server, you can host it and enter the origin in the Windows app's **Connection options** before starting the receiver. Copy or scan the private pairing invitation. The Android controller chooses **Internet relay** and pastes the invitation, or **Smart connect** to try a direct address first before switching to the relay. Both endpoints establish outbound WebSockets; AES-256-GCM protects the controller frames and game rumble with a random pairing key. Never share the invitation. A new invitation is generated when the receiver restarts. On public networks do not choose a direct unencrypted LAN path in Smart connect.

**Browser/iPhone expansion:** the HTTPS relay hosts the controller too. On iPhone open the invitation in Safari, press Connect, grant motion permission when prompted, and optionally add the site to the Home Screen. Other compatible mobile browsers can use the same page. This is a web controller, not a native iOS IPA. Native Android provides the most complete motion and haptic support. Game rumble is Android-only; browser vibration support varies. Windows remains the game receiver.

## If Android cannot find the laptop

- Keep the receiver running. On a trusted network, check that the Windows Wi-Fi profile is **Private**. In Driftlink, **Allow on private LAN** opens an optional Windows setup tool with administrator approval. It creates private local-subnet rules for the installed Python executables on TCP 8765 and UDP 8766.
- If discovery fails, use the manual IPv4 address with port 8765. When multiple addresses are shown, `ipconfig` on Windows can identify the Wi-Fi adapter. Automatic discovery uses UDP broadcast, which routers can block even when a direct address works.
- A guest or campus network may isolate devices. Try your own router, a Windows mobile hotspot, or connect the Android phone by USB and enable **USB tethering**. For USB use the Windows **Ethernet** IPv4 address for the tethered connection if discovery does not find it.
- The default session uses PIN pairing with unencrypted local transport. Use a network you trust. No Driftlink account or cloud service is required. For public networks, use the private VPN mode or your own encrypted relay instead of an exposed LAN connection. The optional CLI TLS mode uses a certificate trusted by the device's OS; Android's local gyro does not need HTTPS.

## Controller layouts

- **Gamepad** uses two analog sticks, a D-pad, face buttons, shoulder controls, analog triggers, and menu/view inputs.
- **Racepad** adds dedicated throttle, brake, clutch, handbrake, configurable gear paddles and camera, and a steering gauge.
- **Wheel** adds a rotating touch wheel around the same driving controls. Drag a finger around the rim to steer. Select **Enable tilt**, hold your phone upright, and tap **Center** for phone-motion steering. Tilt uses Android’s fused rotation sensor where available, with gravity or accelerometer fallback. Settings include range, dead zone, direction, response curve, and steering speed. **Wheel sensitivity** (50–250%, default 125%) controls the steering gain for both touch-wheel drag and physical tilt; higher gains need less movement to reach full steering lock. For GTA V, try 125–160% and Normal/Fast steering speed, then adjust to taste.
- Touch a pedal for full input and drag downward for partial pressure. Xbox only has two analog triggers; additional pedals can use the regular button mappings. The vJoy mode keeps all four pedals as independent analog inputs.
- Tap **Arrange**, drag the playing controls, then tap **Done arranging** to return to play. Each layout remembers its control positions. Use **Reset layout** while arranging to restore the standard positions.
- In Settings save named profiles for steering and mapped driving controls, or import and export JSON. **Lock layout** keeps mode and settings buttons from interrupting play. Android enters immersive mode when you connect or preview. **Fullscreen** in Settings toggles immersive mode. **Pin Android app** uses Android screen pinning if it is available.
- The receiver clears held inputs on signal loss. Returning from another app attempts to resume the existing pairing; use Connect only if the session expired or the receiver was restarted.

## Optional vJoy wheel output

Install [vJoy](https://github.com/BrunnerInnovation/vJoy/releases). In Configure vJoy, enable device 1, axes X, Y, Z, Rx, Ry, and at least 14 buttons. Select **vJoy wheel** before starting the receiver. If the app cannot find the x64 SDK DLL, use **Select DLL** to point it to your installed `vJoyInterface.dll`. Use Racepad or Wheel and bind the axes in a game that supports DirectInput.

| Axis | Control |
|---|---|
| X | Steering |
| Y | Throttle |
| Z | Brake |
| Rx | Clutch |
| Ry | Handbrake |

The Windows window mirrors the phone control positions and shows active controls. **Save diagnostics** writes a local text file without the pairing PIN. The custom button editor is on the phone. Windows output requires the respective third-party driver and has not been hardware-tested here. Simulator-specific automatic game detection, game-driven force feedback, and the truck simulator mouse fix are outside this build.

## 3.0.2 network repair
Run Windows/Repair-Tailscale.cmd after starting the receiver; see Windows/TAILSCALE_REPAIR_README.txt. Android 3.0 is unchanged.

## Version 3.0.2 downloads

- [Driftlink_Tailscale_Repair_3.0.2.zip](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0.2/Driftlink_Tailscale_Repair_3.0.2.zip)
- [SHA256SUMS.txt](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0.2/SHA256SUMS.txt)

The Android client remains [version 3.0](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0/Driftlink_Personal_3.0_Android.apk).

[All versions](https://github.com/ved3185/GTA5-DriftLink/releases). Original deliverable, experimental; hardware checks remain separate.
