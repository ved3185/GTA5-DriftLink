# Driftlink Personal 2.1

Driftlink Personal is a two-app controller. The Android APK contains its own controls and reads the phone’s motion sensors. The Windows companion receives those controls over your local network. It has a live monitor and outputs Xbox gamepad or vJoy inputs, depending on your selection.

## Updating from 2.0

Install the new APK over the old app to keep your paired address and profiles. Start with the new default control positions and use Arrange to save any changes. On Windows, extract the new ZIP. You can keep your existing driver installation.

## First setup for GTA V

1. On an x64 Windows 10 or 11 laptop, extract **Driftlink_Personal_2.1_Windows.zip** and open **Driftlink_Personal → Windows**. Install [64-bit Python 3.12](https://www.python.org/downloads/windows/) with Tcl/Tk included.
2. Install the signed [ViGEmBus 1.22.0 driver](https://github.com/nefarius/ViGEmBus/releases/tag/v1.22.0) if needed. This requires Windows administrator approval. ViGEmBus is the retired driver used for Xbox output.
3. Run **Setup-Windows.cmd** once. After it finishes, run **Start-Driftlink.cmd**. Select **Xbox gamepad**, then click **Start receiver**.
4. On Android 8 or later, download **Driftlink_Personal_2.1_Android.apk** onto your phone and open the file to install it. If Android asks, allow app installs from the browser or file manager you used. Open **Driftlink Personal** once installed.
5. On your own Wi-Fi, tap **Find my PC** on Android. Choose your laptop by name and enter the eight-digit code shown in the Windows app. You can also paste the **Manual address** from the PC app. The Android app opens locally even before the connection is available.
6. Use **Gamepad**. Press **A** or move a stick. Confirm the Windows monitor reacts, then click **Windows controller test** and check the virtual Xbox controller. Open GTA V Story Mode and test walking, camera, and driving.

**Preview** on the PC tests pairing and displays inputs without a driver. It does not send controller input to the game. GTA V and other Windows games have not been tested on physical Windows hardware for this build.

## If Android cannot find the laptop

- Keep the receiver running. On a trusted network, check that the Windows Wi-Fi profile is **Private**. In Driftlink, **Allow on private LAN** opens an optional Windows setup tool with administrator approval. It creates private local-subnet rules for the installed Python executables on TCP 8765 and UDP 8766.
- If discovery fails, use the manual IPv4 address with port 8765. When multiple addresses are shown, `ipconfig` on Windows can identify the Wi-Fi adapter. Automatic discovery uses UDP broadcast, which routers can block even when a direct address works.
- A guest or campus network may isolate devices. Try your own router, a Windows mobile hotspot, or connect the Android phone by USB and enable **USB tethering**. For USB use the Windows **Ethernet** IPv4 address for the tethered connection if discovery does not find it.
- The default session uses PIN pairing with unencrypted local transport. Use a network you trust. The app has no account, external relay, or cloud service. The optional CLI TLS mode uses a certificate trusted by the device's OS; Android's local gyro does not need HTTPS.

## Controller layouts

- **Gamepad** uses two analog sticks, a D-pad, face buttons, shoulder controls, analog triggers, and menu/view inputs.
- **Racepad** adds dedicated throttle, brake, clutch, handbrake, configurable gear paddles and camera, and a steering gauge.
- **Wheel** adds a rotating touch wheel around the same driving controls. Drag a finger around the rim to steer. Select **Enable tilt**, hold your phone upright, and tap **Center** for phone-motion steering. Tilt uses Android’s fused rotation sensor where available, with gravity or accelerometer fallback. Settings include range, dead zone, direction, response curve, and steering speed.
- Touch a pedal for full input and drag downward for partial pressure. Xbox only has two analog triggers; additional pedals can use the regular button mappings. The vJoy mode keeps all four pedals as independent analog inputs.
- Tap **Arrange**, drag the playing controls, then tap **Done arranging** to return to play. Each layout remembers its control positions. Use **Reset layout** while arranging to restore the standard positions.
- In Settings save named profiles for steering and mapped driving controls, or import and export JSON. **Lock layout** keeps mode and settings buttons from interrupting play. Android enters immersive mode when you connect or preview. **Fullscreen** in Settings toggles immersive mode. **Pin Android app** uses Android screen pinning if it is available.
- The receiver clears held inputs on disconnect. After returning from another app, use **Connect** to pair again.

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

## Version 2.1 downloads

- [Driftlink_Personal_2.1_Android.apk](https://github.com/ved3185/GTA5-DriftLink/releases/download/v2.1/Driftlink_Personal_2.1_Android.apk)
- [Driftlink_Personal_2.1_Windows.zip](https://github.com/ved3185/GTA5-DriftLink/releases/download/v2.1/Driftlink_Personal_2.1_Windows.zip)
- [SHA256SUMS.txt](https://github.com/ved3185/GTA5-DriftLink/releases/download/v2.1/SHA256SUMS.txt)

[All versions](https://github.com/ved3185/GTA5-DriftLink/releases). Original deliverable, experimental; hardware checks remain separate.
