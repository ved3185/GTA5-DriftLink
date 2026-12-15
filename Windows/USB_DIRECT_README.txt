DRIFTLINK USB DIRECT 3.0.3
=========================
This is a separate, cable-only launcher patch for your existing Driftlink
3.0 / 3.0.1 Windows folder. It also works alongside the 3.0.2 network repair.
It uses Android Debug Bridge (ADB) reverse port forwarding, NOT USB
tethering. No Tailscale, shared Wi-Fi, internet relay, firewall rule or
Windows network profile change is required for the controller connection.

ONE-TIME PREPARATION
1. Extract this patch. Copy Start-USB-Direct.cmd and usb_direct.py into
   Driftlink_Personal\Windows, next to Start-Driftlink.cmd and companion.py.
   Keep your existing Windows app and Android APK.
2. If you don't already have ADB, download the Windows Android SDK
   Platform-Tools from https://developer.android.com/tools/releases/platform-tools
   using the official download and its terms. Extract the platform-tools
   folder into your Driftlink Windows folder. You should now have:
       Windows\platform-tools\adb.exe
   The launcher also checks normal Android SDK folders and PATH.
3. On your Android phone: Settings > About phone > Software information
   (Samsung) > Build number. Tap Build number seven times. Go back to
   Settings > Developer options > enable USB debugging.
   Do not enable Wireless debugging. Only authorize your own trusted PC.

EACH TIME YOU PLAY
1. Stop any running Driftlink receiver or previous USB Direct launcher.
2. Connect your unlocked phone with a USB DATA cable. USB tethering OFF.
3. Double-click Start-USB-Direct.cmd.
4. Accept the Android "Allow USB debugging?" prompt for your personal PC.
   If setup is waiting, press Enter after approving.
5. Select 1 for Xbox gamepad (GTA V), or 2 for Preview without the driver.
6. The launcher creates a loopback-only receiver and the USB port mapping.
   It displays an 8-digit pairing code and tries to open:
       Phone browser: http://127.0.0.1:8765/
       Windows monitor: http://127.0.0.1:8765/desktop
   If the phone browser does not open, open Chrome on your PHONE and type
   the phone address manually. No IP address from ipconfig is needed.
7. Enter the displayed pairing code and press Connect. Use Gamepad,
   Racepad, or Wheel mode. Enable tilt if the browser supports motion.
8. Keep the launcher window open while playing. When finished, press Enter
   in that window (or Ctrl+C). It stops its receiver and removes its own
   USB port mapping. Disable USB debugging when you no longer need it.

IMPORTANT
- This version uses the existing Driftlink browser controller, not the
  installed Android APK. Its touch controls and wheel layout are retained.
  Browser tilt depends on browser/device motion support; full game-driven
  native Android rumble is unavailable in this USB Direct preview.
- Xbox game output still requires the existing ViGEmBus driver.
- If the cable disconnects, the launcher attempts to recreate its mapping
  on the same authorized phone. Reload/re-pair if the session expired.
- ADB is not included in the ZIP. Download only the official Platform-Tools.
- If ADB reports unauthorized, unlock your phone and approve the prompt.
  If no device appears, try a data cable, another USB port, and Samsung's
  official USB driver if needed. Don't bypass enterprise phone restrictions.
- If the receiver cannot start, run Setup-Windows.cmd or choose Preview
  to test without the virtual Xbox driver. Close the old receiver before
  retrying. No Windows firewall disablement is necessary.
- Campus Wi-Fi may remain connected if authorized. This method creates a
  personal wired controller link; it does not change campus policy and
  does not provide internet connectivity to GTA V.

VALIDATION
27 Python tests passed, including simulated ADB mapping creation, cleanup,
reconnect, conflict handling, and actual loopback receiver pairing/input/
neutralization in Preview mode. Physical Windows/Android USB, Chrome
motion and GTA V driver output still need a real-device test.
