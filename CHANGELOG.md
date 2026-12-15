# Changelog

Historical releases are based on the recovered original deliverables. The unversioned Personal archive is explicitly labeled 2.0 in its README and Android manifest. Versions after 3.0 keep the Android APK unchanged.

| Version | Changes |
| --- | --- |
| **3.0.3** | Optional ADB USB Direct launcher, localhost receiver, USB mapping verification/cleanup/reconnect. Browser controller; no native game rumble. Combined Windows convenience download assembled from 3.0.1 + 3.0.2 + 3.0.3, with original patches retained. |
| **3.0.2** | Windows Tailscale repair resolves the actual assigned adapter/IP, creates scoped rules and checks the receiver; writes a diagnostic report. Hardware verification pending. |
| **3.0.1** | Tkinter-aware Python selection, fallback dashboard and improved startup error handling. |
| **3.0** | Private VPN, encrypted self-hostable relay, Smart connect, browser expansion including iPhone, wheel sensitivity and native light-motor pulse-rate control. |
| **2.3** | Native game vibration forward/feedback, strength control, test rumble, dark blue gaming interface. |
| **2.2** | UDP input with HTTP fallback, session retention and safe neutralization, improved tilt smoothing; signing/package update. |
| **2.1** | Personal layout, control customization and updates to Android/Windows controls. |
| **2.0** | Native Android controller, Windows GUI, configurable profiles and optional vJoy. |
| **1.0** | Original browser controller over trusted LAN with Windows Xbox output and gamepad/drive layouts. |

The 3.0.3 software regression suite has 27 passing tests. Device tests remain pending, as described in Tests/VALIDATION.md. No native iOS or Bluetooth Direct release is claimed.
