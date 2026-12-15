# Driftlink — phone controller for GTA V on Windows

[![Latest source](https://img.shields.io/badge/source-3.0.3-347eff)](Driftlink_Personal_3.0.3_Windows.zip)
[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D4)](SETUP.md)
[![Android](https://img.shields.io/badge/Android-8%2B-3DDC84)](SETUP.md)

Turn your Android phone into a touch and motion controller for PC games. Driftlink's personal controller layouts include **Gamepad**, **Racepad**, and **Wheel**, plus an adjustable steering profile, customizable controls, vibration and a live Windows input monitor.

> **Experimental personal project.** GTA V is the intended use case, but physical Windows driver output, Android motion and vibration, and campus-network connectivity are not certified. Use GTA V Story Mode first. This independent project is not affiliated with Rockstar Games, Microsoft, Android, Tailscale or Gyropad.

![Driftlink gamepad preview](phone-gamepad.jpg)

## Download

| File | Purpose |
| --- | --- |
| [Windows 3.0.3 complete bundle](Driftlink_Personal_3.0.3_Windows.zip) | **Recommended.** Combines the original Windows 3.0.1 release with the 3.0.2 firewall repair and 3.0.3 USB Direct patch. |
| [Android 3.0 APK](Driftlink_Personal_3.0_Android.apk) | Native phone controller; unchanged by later Windows-only patches. |
| [USB Direct patch 3.0.3](Driftlink_USB_Direct_3.0.3.zip) | Add USB Direct to an existing compatible install. |
| [Tailscale repair 3.0.2](Driftlink_Tailscale_Repair_3.0.2.zip) | Optional Windows network diagnostic and scoped firewall repair. |
| [Self-hostable relay 3.0](Driftlink_Personal_3.0_Relay.zip) | Optional HTTPS/WebSocket relay for your own server. |

GitHub file pages include a **Download raw file** option. For older versions, see [all original downloads ](#development-history) and the [changelog](CHANGELOG.md). Verify archive hashes with [SHA-256 checksums](SHA256SUMS.txt).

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

Stop your ordinary receiver. Follow [USB Direct setup](USB_DIRECT.md) to install official ADB and authorize your phone. Run `Start-USB-Direct.cmd` instead of the regular launcher. Choose Xbox output or Preview. On your phone open **http://127.0.0.1:8765/** and enter the current PIN. Keep the launcher open. Turn USB debugging off when finished. No Windows public-network firewall rule is needed for this mode.

## Features and screenshots

The following are **actual interface captures from the recovered source**, rendered in a virtual desktop/browser with preview data. They are not photographs from physical Windows or Android hardware. Demo address and PIN are not live credentials.

| Gamepad | Racepad |
| --- | --- |
| ![Gamepad](phone-gamepad.jpg) | ![Racepad](phone-racepad.jpg) |
| **Wheel** | **Steering settings** |
| ![Wheel](phone-wheel.jpg) | ![Settings](phone-settings.jpg) |

![Windows companion preview](windows-companion.jpg)

[Connection options and pairing screenshots](SCREENSHOTS.md)

- Analog sticks, D-pad, face buttons, triggers and shoulder buttons.
- Dedicated driving pedals, gear shifts, touch steering and gyro tilt.
- Wheel sensitivity (50–250%), steering range, curve, speed and dead zone.
- Native Android game-rumble feedback for Xbox output; strength and 6–30 Hz light-motor pulse-envelope rate.
- Arrange and lock layouts; save, import and export steering profiles.
- Automatic safe input release on communication loss, reconnect handling and latency display.
- Windows preview output and optional vJoy steering-wheel mode for compatible DirectInput games.

## Development history

| Version | Windows download | Android / patch |
| --- | --- | --- |
| 1.0 | [Original Windows ZIP](Driftlink_1.0_Windows.zip) | Browser |
| 2.0 | [Personal Windows ZIP](Driftlink_Personal_Windows.zip) | [Android APK](Driftlink_Personal_Android.apk) |
| 2.1 | [Windows ZIP](Driftlink_Personal_2.1_Windows.zip) | [Android APK](Driftlink_Personal_2.1_Android.apk) |
| 2.2 | [Windows ZIP](Driftlink_Personal_2.2_Windows.zip) | [Android APK](Driftlink_Personal_2.2_Android.apk) |
| 2.3 | [Windows ZIP](Driftlink_Personal_2.3_Windows.zip) | [Android APK](Driftlink_Personal_2.3_Android.apk) |
| 3.0 | [Windows ZIP](Driftlink_Personal_3.0_Windows.zip) | [Android APK](Driftlink_Personal_3.0_Android.apk) · [Relay ZIP](Driftlink_Personal_3.0_Relay.zip) |
| 3.0.1 | [Windows ZIP](Driftlink_Personal_3.0.1_Windows.zip) | Windows hotfix |
| 3.0.2 | [Network repair](Driftlink_Tailscale_Repair_3.0.2.zip) | Windows patch |
| 3.0.3 | [Combined Windows ZIP](Driftlink_Personal_3.0.3_Windows.zip) | [USB Direct patch](Driftlink_USB_Direct_3.0.3.zip) |

All original release archives are preserved without changing their bytes. The newest combined Windows ZIP is a convenience assembly of the base release and later patches. See the [changelog](CHANGELOG.md) for features and dates.

## Full source-code history

[Download the Git bundle](GTA5-DriftLink_Full_History.bundle) to obtain the complete source repository with **nine chronological source commits and nine version tags** (v1.0 through v3.0.3). This preserves source diffs, tags, original archives, documentation and screenshot folders despite the web uploader's flat release-file layout.

With Git installed, place the downloaded bundle in the current directory and run:

```sh
git clone GTA5-DriftLink_Full_History.bundle GTA5-DriftLink-source
cd GTA5-DriftLink-source
git log --oneline --reverse
git tag
```

The source and tests are also inside the combined Windows ZIP. The GitHub web upload commits archive the release files; the downloadable bundle preserves the complete source-by-source history. Import commit dates do not claim to be the original build dates.

## Documentation

- [Installation and daily use](SETUP.md)
- [USB Direct setup](USB_DIRECT.md)
- [Connections and troubleshooting](TROUBLESHOOTING.md)
- [Architecture and security](ARCHITECTURE.md)
- [Screenshots and project evolution](SCREENSHOTS.md)
- [Changelog](CHANGELOG.md)
- [Relay deployment](RELAY_SETUP.md)
- [Validation and limitations](VALIDATION.md)

## Source and testing

```text
Windows/       Python receiver, desktop app, launchers, controller web UI
Android/       Android Java activity, manifest and APK build script
Relay/         Optional HTTPS/WebSocket relay service and deployment files
Tests/         Receiver, transport and startup regression tests
docs/          Guides and actual preview screenshots
downloads/     Original versioned ZIPs/APKs, patches and checksums
```

In the downloaded source repository or extracted combined Windows ZIP, run from the project root after installing Python dependencies:

```sh
python -m pip install cryptography websockets
python -m unittest discover -s Tests -v
```

**27 regression tests passed** at the 3.0.3 integration check. Tests cover safe input, replay protection, receiver pairing, launcher fallback and simulated ADB. The actual USB cable, Windows virtual gamepad, GTA V and phone sensor behavior still need device validation.

Android source builds need the Android 35 SDK/platform tools and a developer's own signing credentials (see [architecture guide](ARCHITECTURE.md)). Private keystores, signing passwords, relay invites and real pairing codes are intentionally excluded.

## Credits

Created for Ved Vishal Patel's personal controller project. Third-party drivers and platform tools must be obtained from their respective official projects. No third-party game files or proprietary controller installer are included. No open-source license has been selected in this repository.
