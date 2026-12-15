# Driftlink 1.0

Driftlink turns an iPhone or Android browser into a controller for a Windows 10 or 11 PC. It runs over your local network and presents a virtual Xbox 360 controller to games. Use **Gamepad** for GTA V on foot, driving, and navigating menus. Use **Drive** for dedicated pedals and tilt or touch steering. No game files need to be installed or changed by Driftlink.

## Start playing with touch controls

1. Extract the entire ZIP into one folder on your Windows laptop. Install [64-bit Python 3.12](https://www.python.org/downloads/windows/) if needed.
2. Install the driver from the [official ViGEmBus 1.22.0 release](https://github.com/nefarius/ViGEmBus/releases/tag/v1.22.0) if you do not already have ViGEmBus. Installing the driver requires Windows administrator approval. This is the final release of the retired project. Then run **Setup-Windows.cmd** to install the companion dependencies. The companion targets x64 Windows. Windows ARM has not been validated.
3. Run **Start-Driftlink.cmd** and leave its window open. If Windows Firewall asks, allow Python on your **private** network. Your phone and laptop should be on the same Wi-Fi. Guest Wi-Fi may block traffic between devices.
4. Open the PC dashboard that appears in your browser. Scan the Wi-Fi QR code with the phone camera or type the displayed address in Safari on iPhone or Chrome on Android. Enter the eight-digit code displayed on the PC.
5. Move a stick and press a button. The PC dashboard shows what the phone sent. Open **Win + R → joy.cpl**, select the Xbox 360 controller, and open **Properties** to confirm that Windows sees the inputs too.
6. Start GTA V with Driftlink already running. Select **Gamepad** on the phone. Start in Story Mode to verify movement, camera, acceleration and braking. GTA V gameplay and GTA Online compatibility were not tested in this build.

The displayed IP can change after switching networks. If several addresses are listed, use the laptop's Wi-Fi IPv4 address from `ipconfig`. If pairing fails on a school, guest or hotel network, try your own router or a Windows mobile hotspot. For USB networking, turn on USB tethering or Personal Hotspot over USB if supported by your phone and Windows setup, then use the laptop's address on that connection. USB tethering is implemented through the same IP connection and needs a hardware check.

## Drive mode

- **Throttle and brake** use RT and LT. Touch for full pressure and drag downward for partial pressure.
- **Handbrake** starts at RB. **Clutch and shift paddles** are configurable Xbox mappings for games that let you bind those controls. GTA V's standard control scheme does not provide manual clutch or gear shift bindings.
- **Drag to steer** works on Wi-Fi immediately. **Enable tilt** uses the browser's orientation data and requires trusted HTTPS.
- **Center** sets your current phone position as neutral. Hold the phone up like a wheel before centering. Left/right feel can be flipped in settings.
- Set lock-to-lock range between 30° and 900°, steering speed, steering curve and dead zone. A 900° setting describes the total range of the virtual wheel. The full range can take more than one phone rotation.
- **Street**, **Simulator**, and **Custom** save separately in the phone browser. Export and import Driftlink JSON profiles in Settings. Import loads into Custom.
- Haptics for gear paddles and steering center use browser vibration where available. Browser support varies, particularly on iPhone. Fullscreen and keeping the screen awake also depend on the browser. On iPhone, Safari's Add to Home Screen or iOS Guided Access can help keep the controls available.

## Enable tilt on iPhone or Android

The default HTTP address supports touch input. Motion sensing requires a trusted HTTPS connection. This is a one-time setup per laptop and phone, with certificate regeneration if your laptop's Wi-Fi IP changes.

1. On Windows, download [mkcert](https://github.com/FiloSottile/mkcert/releases), rename the Windows x64 binary to `mkcert.exe`, and place it beside **Start-Driftlink.cmd**.
2. In PowerShell opened in that folder, run the following using your laptop's actual Wi-Fi IPv4 address in place of `192.168.1.50`.

   ```powershell
   .\mkcert.exe -install
   .\mkcert.exe -cert-file driftlink-cert.pem -key-file driftlink-key.pem 192.168.1.50 127.0.0.1 localhost
   .\mkcert.exe -CAROOT
   ```

3. The last command prints a directory. Copy only **rootCA.pem** from that directory to your own phone. Do not copy **rootCA-key.pem** or **driftlink-key.pem**. Install the public CA in your phone's certificate settings. On iPhone, install the downloaded profile, then enable its full trust in **Settings → General → About → Certificate Trust Settings**. On Android, use **Install a certificate → CA certificate** in Settings and open Chrome. For screenshots and platform details, see [mkcert's mobile notes](https://github.com/FiloSottile/mkcert#mobile-devices).
4. Restart **Start-Driftlink.cmd**. It sees the two PEM files and switches to HTTPS. Open the HTTPS link whose IP matches the certificate. Confirm that the browser accepts the certificate and then pair again. Select **Drive → Enable tilt**, approve the motion prompt if shown, and tap **Center**.

If organization policy blocks trusted certificates or if the browser won't deliver orientation events, touch steering is available. Keep the browser in the foreground. Driftlink releases all axes and buttons after a connection interruption and clears the session if it misses inputs for about 400 ms. Pair again under Settings after switching apps or losing the connection. Use your own Wi-Fi since the default HTTP session is unencrypted. Neither the controller nor the dashboard uses an online account or external server.

## Preview without the Windows driver

Run `python companion.py --demo` with Python 3.11 or later. Open the printed controller link and use the pairing code. The dashboard shows incoming inputs in demo mode, but no system controller is created. QR codes appear if the optional `qrcode` package is installed.

## Relationship to Gyropad

Gyropad's [Google Play listing](https://play.google.com/store/apps/details?id=com.sharperstudio.gyropad), [PC documentation](https://bilalshakoor.github.io/Gyropad/pc/), and [release notes](https://github.com/BilalShakoor/Gyropad/releases) describe a racing layout, a full gamepad layout, tilt tuning, Wi-Fi and USB, profiles, a Windows monitor, and vJoy integration. Driftlink implements the first six areas through a browser and an Xbox-compatible output. The attached Windows installer was inspected as a file to identify its format. Driftlink has its own code and controls.

Remaining differences include a standalone native phone app, automatic discovery by PC name, direct vJoy/DirectInput wheel output, a drag-and-drop layout editor, the original's sensor-fusion pipeline, Windows game rumble, and the truck simulator mouse fix. Driftlink reads the phone browser's OS-provided orientation and does not force an accelerometer fallback if the browser supplies no orientation events.

## Version 1.0 downloads

- [Driftlink_1.0_Windows.zip](https://github.com/ved3185/GTA5-DriftLink/releases/download/v1.0/Driftlink_1.0_Windows.zip)
- [SHA256SUMS.txt](https://github.com/ved3185/GTA5-DriftLink/releases/download/v1.0/SHA256SUMS.txt)

[All versions](https://github.com/ved3185/GTA5-DriftLink/releases). Original deliverable, experimental; hardware checks remain separate.

## Preview

![Actual source preview](docs/screenshots/gamepad.jpg)
