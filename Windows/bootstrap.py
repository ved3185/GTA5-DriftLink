"""Driftlink 3.0.1 Windows setup and Tk-independent startup."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PACKAGES = ["vgamepad==0.2.0", "qrcode==8.2", "cryptography>=44", "websockets==16.0"]
PROBE = r"""
import json, struct, sys
info = dict(version=list(sys.version_info[:3]), bits=8*struct.calcsize("P"),
            base=getattr(sys, "_base_executable",sys.executable), tk=False,
            venv=False, detail="")
try:
    import venv, ensurepip
    info["venv"] = True
except ImportError:
    pass
try:
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    root.update_idletasks()
    root.destroy()
    info["tk"] = True
except Exception as e:
    info["detail"] = str(e)
print(json.dumps(info))
"""


def python_in(environment):
    return environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def probe(executable):
    try:
        result = subprocess.run([str(executable), "-c", PROBE], capture_output=True,
                                text=True, errors="replace", timeout=12)
        if result.returncode:
            return None
        info = json.loads(result.stdout.strip().splitlines()[-1])
        if not isinstance(info, dict):
            return None
        return info
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def usable(info):
    return bool(info and info["bits"] == 64 and tuple(info["version"][:2]) >= (3, 11))


def preference(info):
    version = tuple(info["version"][:2])
    rank = {(3, 12): 3, (3, 11): 2, (3, 13): 1}.get(version, 0)
    # A working desktop takes priority, then prefer the documented CPython versions.
    return (bool(info["tk"]), rank, tuple(info["version"]))


def candidates():
    paths = [Path(getattr(sys, "_base_executable", sys.executable)), Path(sys.executable)]
    if os.name == "nt":
        launcher = shutil.which("py")
        if launcher:
            try:
                result = subprocess.run([launcher, "-0p"], capture_output=True, text=True,
                                        errors="replace", timeout=5)
                for line in result.stdout.splitlines():
                    match = re.search(r'([A-Za-z]:\\.*?python\.exe)\s*"?\s*$', line, re.I)
                    if match:
                        paths.append(Path(match.group(1)))
            except (OSError, subprocess.SubprocessError):
                pass
        local = os.environ.get("LOCALAPPDATA")
        if local:
            paths.extend((Path(local) / "Programs/Python").glob("Python*/python.exe"))
        for variable in ("ProgramFiles", "ProgramW6432"):
            directory = os.environ.get(variable)
            if directory:
                paths.extend(Path(directory).glob("Python*/python.exe"))
    found = shutil.which("python")
    if found:
        paths.append(Path(found))
    seen = set()
    for path in paths:
        key = os.path.normcase(str(path))
        # Skip Store aliases which can open a Store window if Python isn't installed.
        if key in seen or "microsoft\\windowsapps\\python.exe" in key.lower():
            continue
        seen.add(key)
        if path.is_file():
            yield path


def choose_python(paths=None):
    usable_options = []
    for path in candidates() if paths is None else paths:
        info = probe(path)
        if usable(info) and info["venv"]:
            usable_options.append((path, info))
    return max(usable_options, key=lambda pair: preference(pair[1]), default=None)


def setup():
    selected = choose_python()
    if selected is None:
        print("No compatible 64-bit Python 3.11+ with venv was found.")
        print("Install standard 64-bit Python with pip and Tcl/Tk from python.org/downloads/windows/")
        return 1
    executable, info = selected
    # Build from the actual base Python, not whichever unrelated venv launched setup.
    executable = Path(info["base"])
    print("Selected Python:", executable, flush=True)
    print("Tkinter:", "available" if info["tk"] else "not available; browser dashboard will work instead", flush=True)
    target = python_in(ENV)
    previous = probe(target) if target.is_file() else None
    same_base = bool(previous and usable(previous) and
                     os.path.normcase(previous["base"]) == os.path.normcase(str(executable)) and
                     previous["version"][:2] == info["version"][:2])
    if ENV.exists() and not same_base:
        backup = ROOT / (".venv-backup-" + str(time.time_ns()))
        try:
            ENV.rename(backup)
        except OSError:
            print("The previous environment is in use. Close Driftlink or extract into a new folder.")
            return 1
        print("Previous environment preserved:", backup.name)
    env = dict(os.environ, VGAMEPAD_SKIP_VIGEMBUS_INSTALL="true")
    try:
        if not same_base:
            subprocess.run([str(executable), "-m", "venv", str(ENV)], check=True)
        subprocess.run([str(target), "-m", "pip", "install", *PACKAGES], check=True, env=env)
    except (OSError, subprocess.CalledProcessError) as error:
        print("Setup failed:", error)
        print("Check your internet connection and your Python installation, then rerun setup.")
        return 1
    verify = probe(target)
    if not usable(verify):
        print("The new environment could not start. Reinstall Python and rerun setup.")
        return 1
    print("\nSetup complete. Run Start-Driftlink.cmd.")
    if not verify["tk"]:
        print("Tkinter is missing or not working. Start will use the browser dashboard.")
        print("To restore the full window, modify Python and enable Tcl/Tk and IDLE, then rerun setup.")
    return 0


def firewall():
    if os.name != "nt":
        print("The Windows firewall action is available on Windows only.")
        return
    import ctypes
    script = ROOT / "Allow-Private-Network.ps1"
    args = subprocess.list2cmdline(["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
                                    sys.executable, getattr(sys, "_base_executable", sys.executable)])
    result = ctypes.windll.shell32.ShellExecuteW(None, "runas", "powershell.exe", args, None, 1)
    if result <= 32:
        print("Windows did not open the firewall setup tool.")


def browser_mode():
    print("\nDriftlink 3.0.1 | Browser dashboard")
    print("Keep this console open while playing. Press Ctrl+C to stop the receiver.")
    while True:
        print("\n1. Xbox gamepad (GTA V)\n2. vJoy wheel\n3. Preview (no driver)\n4. Allow private LAN / Tailscale\n5. Exit")
        choice = input("Choose [1-5]: ").strip()
        if choice in ("1", "2", "3"):
            break
        if choice == "4":
            firewall()
        elif choice == "5":
            return 0
        else:
            print("Choose 1, 2, 3, 4 or 5.")
    args = []
    if choice == "2":
        args += ["--mode", "wheel"]
        device = input("vJoy device ID [1]: ").strip() or "1"
        if not device.isascii() or not device.isdigit() or not 1 <= int(device) <= 16:
            print("Device ID must be 1-16.")
            return 1
        args += ["--device", device]
        dll = input("vJoyInterface.dll path (Enter for auto-detect): ").strip().strip('"')
        if dll:
            args += ["--vjoy-dll", dll]
    elif choice == "3":
        args += ["--demo"]
    relay = input("HTTPS relay origin (Enter to skip; Tailscale does not need a relay): ").strip()
    if relay:
        try:
            from relay_client import normalize_url
            args += ["--relay-url", normalize_url(relay)]
        except (ValueError, ImportError) as error:
            print("Relay is unavailable:", error)
            return 1
    print("Starting receiver. Dashboard: http://127.0.0.1:8765/desktop", flush=True)
    # Same receiver and security rules as the graphical launcher, no Tkinter required.
    from companion import main
    sys.argv = [str(ROOT / "companion.py"), *args]
    try:
        main()
    except KeyboardInterrupt:
        pass
    return 0


def start(force_browser=False):
    if force_browser:
        return browser_mode()
    info = probe(sys.executable)
    if info and info["tk"]:
        return subprocess.call([sys.executable, str(ROOT / "desktop.py")])
    print("Tkinter is unavailable in this Python installation.")
    if info and info.get("detail"):
        print("Reason:", info["detail"])
    print("Switching to the browser-based controller dashboard.")
    return browser_mode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("setup", "start", "browser"))
    action = parser.parse_args().action
    try:
        return setup() if action == "setup" else start(action == "browser")
    except (KeyboardInterrupt, EOFError):
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
