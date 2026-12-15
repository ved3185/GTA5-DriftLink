"""Driftlink USB Direct: local-only receiver + Android ADB reverse tunnel.

Requires the official Android SDK Platform-Tools on the PC and explicit USB
debugging authorization on the owner's phone. No LAN/VPN/firewall changes.
"""
import argparse
from collections import deque
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parent
PORT = 8765
ENDPOINT = f"http://127.0.0.1:{PORT}"
TOOLS_URL = "https://developer.android.com/tools/releases/platform-tools"


class USBError(RuntimeError):
    pass


def find_adb():
    executable = "adb.exe" if os.name == "nt" else "adb"
    candidates = [ROOT / "platform-tools" / executable,
                  ROOT / "tools" / "platform-tools" / executable]
    for key in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        root = os.environ.get(key)
        if root:
            candidates.append(Path(root) / "platform-tools" / executable)
    if os.environ.get("LOCALAPPDATA"):
        candidates.append(Path(os.environ["LOCALAPPDATA"]) / "Android" / "Sdk" / "platform-tools" / executable)
    downloads = Path.home() / "Downloads"
    candidates += [downloads / "platform-tools" / executable,
                   downloads / "platform-tools-latest-windows" / "platform-tools" / executable]
    for file in candidates:
        if file.is_file():
            return str(file)
    return shutil.which(executable)


def adb_call(adb, *args, timeout=8):
    env = dict(os.environ)
    # Always use the local ADB server, never an environment-selected remote server.
    for key in ("ADB_SERVER_SOCKET", "ANDROID_ADB_SERVER_ADDRESS",
                "ANDROID_ADB_SERVER_PORT", "ANDROID_SERIAL"):
        env.pop(key, None)
    try:
        result = subprocess.run([adb, *args], capture_output=True, text=True,
                                errors="replace", timeout=timeout, env=env,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as error:
        raise USBError(f"ADB command could not complete: {error}") from error
    return result


def require(result):
    if result.returncode:
        message = (result.stderr or result.stdout or "ADB command failed").strip()
        raise USBError(message)
    return result.stdout.strip()


def usb_serial(adb):
    # -d permits a directly attached USB device, not emulators or wireless debugging.
    if require(adb_call(adb, "-d", "get-state")) != "device":
        raise USBError("The USB phone is not ready.")
    serial = require(adb_call(adb, "-d", "get-serialno"))
    if not serial or serial == "unknown" or "\n" in serial:
        raise USBError("Could not identify exactly one attached USB phone.")
    return serial


class ReverseTunnel:
    def __init__(self, adb, serial, port=PORT):
        self.adb = adb
        self.serial = serial
        self.remote = f"tcp:{port}"
        self.local = f"tcp:{port}"
        self.owned = False

    def call(self, *args):
        return require(adb_call(self.adb, "-s", self.serial, *args))

    def mappings(self):
        data = self.call("reverse", "--list")
        result = {}
        for line in data.splitlines():
            fields = line.split()
            if len(fields) >= 2 and fields[-2].startswith("tcp:"):
                result[fields[-2]] = fields[-1]
        return result

    def ensure(self):
        # A reconnect must still be the same physically attached phone.
        if usb_serial(self.adb) != self.serial:
            raise USBError("A different USB phone is connected.")
        old = self.mappings().get(self.remote)
        if old == self.local:
            return False
        if old is not None:
            raise USBError(f"Android port {self.remote} is already mapped to {old}; no existing mapping was overwritten.")
        self.call("reverse", "--no-rebind", self.remote, self.local)
        self.owned = True
        if self.mappings().get(self.remote) != self.local:
            raise USBError("ADB did not confirm the requested reverse mapping.")
        return True

    def open_phone(self):
        self.call("shell", "am", "start", "-a", "android.intent.action.VIEW",
                  "-d", ENDPOINT + "/")

    def close(self):
        if not self.owned:
            return
        try:
            if usb_serial(self.adb) == self.serial and self.mappings().get(self.remote) == self.local:
                self.call("reverse", "--remove", self.remote)
        except USBError:
            pass
        self.owned = False


def local_status(port=PORT):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f"http://127.0.0.1:{port}/status", timeout=1) as response:
        return json.load(response)


class Receiver:
    def __init__(self, demo=False, port=PORT):
        self.demo = demo
        self.port = port
        self.child = None
        self.logs = deque(maxlen=12)

    def start(self):
        if not (ROOT / "companion.py").is_file():
            raise USBError("Copy this USB Direct patch next to companion.py in the Driftlink Windows folder.")
        try:
            with socket.create_connection(("127.0.0.1", self.port), timeout=.4):
                raise USBError(f"Port {self.port} is already in use. Stop the ordinary Driftlink receiver first.")
        except OSError:
            pass
        command = [sys.executable, "-u", str(ROOT / "companion.py"), "--port", str(self.port),
                   "--bind", "127.0.0.1", "--no-browser", "--parent-pipe"]
        if self.demo:
            command.append("--demo")
        self.child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      text=True, encoding="utf-8", errors="replace",
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

        def collect():
            for line in self.child.stdout:
                self.logs.append(line.rstrip())
        threading.Thread(target=collect, daemon=True).start()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if self.child.poll() is not None:
                time.sleep(.05)
                raise USBError("Receiver could not start.\n" + "\n".join(self.logs))
            try:
                data = local_status(self.port)
                if data.get("pin") and data.get("urls") == [f"http://127.0.0.1:{self.port}"] and bool(data.get("demo")) == self.demo:
                    return data
            except (OSError, ValueError):
                pass
            time.sleep(.12)
        raise USBError("Timed out waiting for the local-only receiver.")

    def close(self):
        if self.child is None:
            return
        try:
            if self.child.stdin and not self.child.stdin.closed:
                self.child.stdin.close()
            self.child.wait(timeout=4)
        except (OSError, subprocess.TimeoutExpired):
            self.child.terminate()
            try:
                self.child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.child.kill()
                self.child.wait()
        finally:
            if self.child.stdout:
                self.child.stdout.close()


def monitor(tunnel, stop):
    lost = False
    while not stop.wait(2):
        try:
            created = tunnel.ensure()
            if lost or created:
                print("\nUSB connection restored. If necessary, reload the phone page and pair again.", flush=True)
            lost = False
        except USBError:
            if not lost:
                print("\nUSB connection paused. Reconnect the same authorized phone and cable.", flush=True)
            lost = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", help="Path to official Android SDK adb executable")
    parser.add_argument("--preview", action="store_true", help="Test without a Windows gamepad driver")
    args = parser.parse_args()
    print("Driftlink USB Direct | 3.0.3")
    print("No Wi-Fi, Tailscale, USB tethering or relay needed.")
    adb = args.adb or find_adb()
    if not adb:
        print("Official Android Platform-Tools not found.")
        print("Download the Windows ZIP from:", TOOLS_URL)
        print("Extract the platform-tools folder next to this launcher and run again.")
        if input("Open the official download page now? [Y/n]: ").strip().lower() != "n":
            webbrowser.open(TOOLS_URL)
        return 1
    receiver = None
    tunnel = None
    stop = threading.Event()
    worker = None
    try:
        print("Use a USB data cable; turn off USB tethering; unlock the phone.")
        print("Enable USB debugging and approve this trusted PC on the phone.")
        try:
            serial = usb_serial(adb)
        except USBError as error:
            print("Phone is not ready:", error)
            input("After connecting and approving USB debugging, press Enter: ")
            serial = usb_serial(adb)
        print("USB phone authorized.")
        demo = args.preview
        if not demo:
            selected = input("Output: 1 = Xbox gamepad (GTA V), 2 = Preview [1]: ").strip()
            if selected not in ("", "1", "2"):
                raise USBError("Choose 1 or 2.")
            demo = selected == "2"
        receiver = Receiver(demo)
        data = receiver.start()
        tunnel = ReverseTunnel(adb, serial)
        tunnel.ensure()
        print("\nUSB DIRECT READY")
        print("Pairing code:", data["pin"])
        print("Phone Chrome:", ENDPOINT + "/")
        print("Windows dashboard:", ENDPOINT + "/desktop")
        print("Enter the pairing code on the phone controller page.")
        try:
            tunnel.open_phone()
        except USBError:
            print("Please type the phone Chrome address manually.")
        try:
            webbrowser.open(ENDPOINT + "/desktop")
        except (OSError, webbrowser.Error):
            print("Open the Windows dashboard address manually.")
        worker = threading.Thread(target=monitor, args=(tunnel, stop), daemon=True)
        worker.start()
        input("\nKeep this window open while playing. Press Enter to stop USB Direct.\n")
        return 0
    except USBError as error:
        print("\nUSB Direct could not start:", error)
        print("Check the cable, USB debugging authorization, and that the old receiver is stopped.")
        return 1
    except KeyboardInterrupt:
        return 0
    except EOFError:
        return 1
    finally:
        stop.set()
        if worker:
            worker.join(timeout=45)
        try:
            if receiver:
                receiver.close()
        finally:
            if tunnel:
                tunnel.close()
            print("USB Direct stopped. Turn off USB debugging when finished.")


if __name__ == "__main__":
    raise SystemExit(main())
