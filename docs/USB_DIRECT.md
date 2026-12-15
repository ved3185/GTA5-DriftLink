# USB Direct (3.0.3)

Use this mode if local Wi-Fi, VPN or USB tethering is unavailable. It forwards TCP directly through an authorized USB debugging cable, independent of Wi-Fi and without opening a LAN listener.

## One-time setup

1. Extract the [Windows 3.0.3 complete bundle](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0.3/Driftlink_Personal_3.0.3_Windows.zip) and run Setup-Windows.cmd. If already using compatible 3.0/3.0.1, copy the two files from the [USB Direct patch](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0.3/Driftlink_USB_Direct_3.0.3.zip) into the existing Windows folder.
2. Download official [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools) for Windows. Accept the official terms, extract platform-tools beside Start-USB-Direct.cmd, so Windows/platform-tools/adb.exe exists. A normal Android SDK or ADB on PATH also works.
3. Samsung: Settings > About phone > Software information > tap Build number seven times. Other phones: find Build number under About phone. Go to Developer options, enable **USB debugging**. Do not enable wireless debugging. Only authorize your own PC.

## Connect

1. Stop the normal Driftlink receiver before starting USB Direct.
2. Connect the phone with a USB data cable and unlock it. USB tethering can be OFF.
3. Run Start-USB-Direct.cmd. Approve the USB debugging prompt on your phone.
4. Choose 1 (Xbox gamepad) or 2 (Preview).
5. Open Chrome on the phone at **http://127.0.0.1:8765/**. The launcher attempts to open it automatically.
6. Enter the eight-digit pairing code printed by the launcher. On Windows, the dashboard is http://127.0.0.1:8765/desktop.
7. Keep the console open. Press Enter to stop and remove the mapping owned by the launcher. Turn USB debugging off when not needed.

No LAN address, tethering adapter, Tailscale login, relay or public firewall exception is required. The phone browser uses the existing controller interface; native APK game rumble isn't available in this mode. Browser orientation events and motion permission support depend on the device/browser. Windows Xbox output still needs ViGEmBus.

## If it fails

- Missing ADB: install the official Platform-Tools as above.
- Unauthorized or offline: unlock the phone, allow debugging on your trusted PC, try another data cable or USB port. If necessary, install the official phone manufacturer USB driver.
- Port already in use: stop any other Driftlink receiver or application on TCP 8765. The launcher will not overwrite an existing conflicting ADB mapping.
- Controller page works but the game does not: check the virtual controller in joy.cpl and select Xbox output rather than Preview.
- Reconnecting: the launcher attempts to restore its mapping on the same authorized USB phone. Reload and pair again if necessary.
- Do not bypass administrator or organization-managed USB restrictions.

This is a tested software preview, not a claim of confirmed physical Android/Windows operation. Bluetooth Direct is a future feature and not included.
