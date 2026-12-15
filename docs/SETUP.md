# Setup and daily use

## Requirements
- x64 Windows 10/11 PC, GTA V or another XInput-compatible game.
- Android 8+ phone for the native APK. Browser controller works on compatible mobile browsers, including iPhone for the HTTPS relay (not a native iOS app).
- Python 3.12 (or 3.11) 64-bit with pip and Tcl/Tk. Download from [python.org](https://www.python.org/downloads/windows/).
- [ViGEmBus 1.22.0](https://github.com/nefarius/ViGEmBus/releases/tag/v1.22.0) for Xbox output. It is retired; Preview does not require it.
- Separate [vJoy driver](https://github.com/BrunnerInnovation/vJoy/releases) for optional DirectInput wheel output.

## Install on Windows
1. Download the [combined Windows 3.0.3 package](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0.3/Driftlink_Personal_3.0.3_Windows.zip). Extract it completely; do not run CMD files inside the ZIP viewer.
2. Open Driftlink_Personal > Windows. Install Python and your chosen virtual controller driver.
3. Double-click Setup-Windows.cmd. Wait for setup to finish.
4. Double-click Start-Driftlink.cmd. Choose Preview for a first test, then Xbox gamepad for GTA V.
5. Start receiver. The pairing PIN and addresses appear in the companion.
6. If Tkinter is missing, the launcher uses the browser dashboard and console menu. To restore the native GUI, modify Python to include Tcl/Tk and IDLE and rerun setup.

![Windows companion](screenshots/windows-companion.jpg)

## Install on Android
1. Download the [signed Android 3.0 APK](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0.3/Driftlink_Personal_3.0_Android.apk) from this repository to your phone.
2. Open the APK with your file manager. Android may ask for permission to install from that source; allow only the trusted source for this installation, then revoke the permission if not needed.
3. Open Driftlink 3.0. On a trusted local network use Find my PC, or type the IP and port from the PC. Enter the eight-digit PIN.
4. Test with Preview first, then restart the receiver using Xbox gamepad. Open Windows Run (Win+R) and type joy.cpl; verify inputs in the controller properties.
5. Start GTA V in Story Mode and select Gamepad on your phone.

Upgrades: Android 2.2 and 2.3 share the stable signing identity with 3.0; 2.0/2.1 use an older package/signing identity and may install separately. Do not uninstall to resolve a signing mismatch unless you have backed up profiles and understand that uninstalling removes local data.

## Play
- **Gamepad:** use for walking, camera, combat and menus.
- **Racepad:** pedals, gear shift, touch steering or Enable tilt.
- **Wheel:** rotate the on-screen wheel or tilt the phone. Tap Center to recalibrate.
- Settings: choose a profile, steering range, response curve and wheel sensitivity. Start around 125–150%, Normal speed and 4% dead zone; tune for the game.
- Vibration: game vibration requires the native Android app and Xbox output. Change strength and light-motor pulse rate in Settings; use Test phone rumble in Windows.
- Arrange controls, then lock the layout to prevent accidental edits.

![Wheel layout](screenshots/phone-wheel.jpg)

## End a session
Disconnect the phone, stop the PC receiver and close the companion. For USB Direct, press Enter in its console and disable USB debugging after use. For relay, never publish the invitation.
