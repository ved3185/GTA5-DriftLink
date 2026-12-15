# Driftlink 3.0.3 — phone controller for GTA V on Windows

[![Latest source](https://img.shields.io/badge/source-3.0.3-347eff)](https://github.com/ved3185/GTA5-DriftLink/releases/latest)
[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4)](docs/SETUP.md)
[![Android](https://img.shields.io/badge/Android-8%2B-3DDC84)](docs/SETUP.md)

Turn your Android phone into a touch and motion controller for PC games. Driftlink's personal controller layouts include **Gamepad**, **Racepad**, and **Wheel**, plus an adjustable steering profile, customizable controls, vibration and a live Windows input monitor.

> **Experimental personal project.** GTA V is the intended use case, but physical Windows driver output, Android motion and vibration, and campus-network connectivity are not certified. Use GTA V Story Mode first. This independent project is not affiliated with Rockstar Games, Microsoft, Android, Tailscale or Gyropad.

![Driftlink gamepad preview](docs/screenshots/phone-gamepad.jpg)

## Download

| File | Purpose |
| --- | --- |
| [Windows 3.0.3 complete bundle](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0.3/Driftlink_Personal_3.0.3_Windows.zip) | **Recommended.** Combines the original Windows 3.0.1 release with the 3.0.2 firewall repair and 3.0.3 USB Direct patch. |
| [Android 3.0 APK](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0.3/Driftlink_Personal_3.0_Android.apk) | Native phone controller; unchanged by later Windows-only patches. |
| [USB Direct patch 3.0.3](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0.3/Driftlink_USB_Direct_3.0.3.zip) | Add USB Direct to an existing compatible install. |
| [Tailscale repair 3.0.2](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0.3/Driftlink_Tailscale_Repair_3.0.2.zip) | Optional Windows network diagnostic and scoped firewall repair. |
| [Self-hostable relay 3.0](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0.3/Driftlink_Personal_3.0_Relay.zip) | Optional HTTPS/WebSocket relay for your own server. |

Installer files are attached to [v3.0.3 Release](https://github.com/ved3185/GTA5-DriftLink/releases/tag/v3.0.3). Verify file integrity with [SHA-256 checksums](https://github.com/ved3185/GTA5-DriftLink/releases/download/v3.0.3/SHA256SUMS.txt). Older installers are available under Releases.

## Quick start

1. Extract the latest Windows ZIP. Open `Driftlink_Personal/Windows`.
2. Install standard [64-bit Python for Windows](https://www.python.org/downloads/windows/) with pip and Tcl/Tk (3.12 recommended). Install the [ViGEmBus 1.22.0 driver](https://github.com/nefarius/ViGEmBus/releases/tag/v1.22.0) if Xbox output is needed. The driver is retired; use only its official release and approve the installer on your own PC.
3. Run `Setup-Windows.cmd`, then `Start-Driftlink.cmd`.
4. Select **Preview** to check pairing without drivers, or **Xbox gamepad** for GTA V. Start receiver.
5. Install the Android APK, open Driftlink, choose a connection mode and enter the PC address and current pairing code.
6. Confirm input changes in the Windows monitor and run `joy.cpl` to check the virtual controller before starting GTA V.

### Connection modes

| Mode | What it needs | Notes |
| --- | --- | --- |
| Local Wi-Fi / USB tethering | Trusted private network or personal USB network adapter | Native Android; UDP with HTTP fallback. |
| Private VPN (Tailscale) | Both devices on an authorized private tailnet | Different Wi-Fi networks possible; permits may vary. |
| Smart connect | Direct address + configured relay invitation | Tries direct and falls back to the encrypted relay. |
| Internet relay | Self-hosted trusted HTTPS relay | Private invite; the relay is **not deployed** by this repo. |
| USB Direct (3.0.3) | USB data cable + official ADB + debugging authorization | **No shared Wi-Fi, VPN or tethering required.** Browser controller; native game rumble unavailable. |

### USB Direct for restricted Wi-Fi

Stop your ordinary receiver. Follow [USB Direct setup](docs/USB_DIRECT.md) to install official ADB and authorize your phone. Run `Start-USB-Direct.cmd` instead of the regular launcher. Choose Xbox output or Preview. On your phone open **http://127.0.0.1:8765/** and enter the current PIN. Keep the launcher open. Turn USB debugging off when finished. No Windows public-network firewall rule is needed for this mode.

## Features and screenshots

The following are **actual interface captures from the recovered source**, rendered in a virtual desktop/browser with preview data. They are not photographs from physical Windows or Android hardware. Demo address and PIN are not live credentials.

| Gamepad | Racepad |
| --- | --- |
| ![Gamepad](docs/screenshots/phone-gamepad.jpg) | ![Racepad](docs/screenshots/phone-racepad.jpg) |
| **Wheel** | **Steering settings** |
| ![Wheel](docs/screenshots/phone-wheel.jpg) | ![Settings](docs/screenshots/phone-settings.jpg) |

![Windows companion preview](docs/screenshots/windows-companion.jpg)

[Connection options and pairing screenshots](docs/SCREENSHOTS.md)

- Analog sticks, D-pad, face buttons, triggers and shoulder buttons.
- Dedicated driving pedals, gear shifts, touch steering and gyro tilt.
- Wheel sensitivity (50–250%), steering range, curve, speed and dead zone.
- Native Android game-rumble feedback for Xbox output; strength and 6–30 Hz light-motor pulse-envelope rate.
- Arrange and lock layouts; save, import and export steering profiles.
- Automatic safe input release on communication loss, reconnect handling and latency display.
- Windows preview output and optional vJoy steering-wheel mode for compatible DirectInput games.

## Previous versions

Only the latest source and documentation are on the main branch. For all older versions, original installers, and release notes, open [GitHub Releases](https://github.com/ved3185/GTA5-DriftLink/releases). Each version has its own tagged source commit.

## Documentation

- [Installation and daily use](docs/SETUP.md)
- [USB Direct setup](docs/USB_DIRECT.md)
- [Connections and troubleshooting](docs/TROUBLESHOOTING.md)
- [Architecture and security](docs/ARCHITECTURE.md)
- [Screenshots](docs/SCREENSHOTS.md)
- [Changelog](CHANGELOG.md)
- [Relay deployment](Relay/README.md)
- [Validation and limitations](Tests/VALIDATION.md)

## Source and testing

```text
Windows/       Python receiver, desktop app, launchers, controller web UI
Android/       Android Java activity, manifest and APK build script
Relay/         Optional HTTPS/WebSocket relay service and deployment files
Tests/         Receiver, transport and startup regression tests
docs/          Guides and actual preview screenshots
```

Run from the project root after installing Python dependencies:

```sh
python -m pip install cryptography websockets
python -m unittest discover -s Tests -v
```

**27 regression tests passed** at the 3.0.3 integration check. Tests cover safe input, replay protection, receiver pairing, launcher fallback and simulated ADB. The actual USB cable, Windows virtual gamepad, GTA V and phone sensor behavior still need device validation.

Android source builds need the Android 35 SDK/platform tools and a developer's own signing credentials (see [architecture guide](docs/ARCHITECTURE.md)). Private keystores, signing passwords, relay invites and real pairing codes are intentionally excluded.

## Credits

Created for Ved Vishal Patel's personal controller project. Third-party drivers and platform tools must be obtained from their respective official projects. No third-party game files or proprietary controller installer are included. No open-source license has been selected in this repository.
