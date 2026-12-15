# Architecture, build and security

- Windows: Python standard-library HTTP service, UDP snapshot receiver, watchdog and output adapter (Xbox through vgamepad/ViGEmBus or optional vJoy). Tk desktop companion or browser dashboard. Preview mode does not write OS driver inputs.
- Android: Java activity hosts the local packaged HTML/CSS/JS controller, bridges motion, vibration and networking, and saves profiles. Local transport uses paired HTTP/TCP and sequenced UDP snapshots. A short input watchdog releases stale controls.
- Relay: optional aiohttp opaque WebSocket relay, Caddy HTTPS reverse proxy, random invitation/key and authenticated AES-GCM payloads. The server sees room identifiers and traffic metadata; it does not need the AES key. Browser code is served by the relay host, so only use infrastructure you trust. Do not put the invite, keys or PIN in an issue or repository.
- USB Direct: Windows receiver is bound to 127.0.0.1 only, and ADB reverse maps phone localhost:8765 to PC localhost:8765. It confirms the authorized physical USB device, avoids overwriting conflicting mappings, and attempts reconnection on the same phone. The existing browser controller supplies the input.

## Run the Python tests

```sh
python -m pip install cryptography websockets
python -m unittest discover -s Tests -v
```

## Rebuild the Android APK

Android/build-apk.sh expects a JDK, Android SDK platform android-35, build tools, and a developer-provided PKCS#12 signing key with alias driftlink. On a compatible Bash build environment:

```sh
export ANDROID_SDK_ROOT=/path/to/android-sdk
bash Android/build-apk.sh /private/path/signing.p12 /path/to/Driftlink.apk
```

Keep your private signing key and password outside the repository. You can supply the password through a private file using DRIFTLINK_SIGN_PASS_FILE. A different signing key cannot update an existing installation with the same package ID; use a distinct package ID for independently signed builds or follow your device's supported migration procedure. The original signed release APKs are distributed in downloads. No private signing backup is published.

Third-party runtime and drivers are not bundled. Install from their official repositories. The optional relay deployment is described in Relay/README.md; it is not hosted by GitHub Pages.
