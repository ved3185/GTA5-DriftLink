"""Driftlink LAN receiver and Xbox 360 output."""
import argparse
import hmac
import ipaddress
import shutil
import subprocess
import json
import secrets
import socket
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from discovery import listen
from wheel import Wheel

ROOT = Path(__file__).resolve().parent
BUTTONS = {
    "up": 0x0001, "down": 0x0002, "left": 0x0004, "right": 0x0008,
    "menu": 0x0010, "view": 0x0020, "ls": 0x0040, "rs": 0x0080,
    "lb": 0x0100, "rb": 0x0200, "a": 0x1000, "b": 0x2000, "x": 0x4000, "y": 0x8000,
}


def axis(value, minimum):
    if type(value) not in (int, float) or not minimum <= value <= 1:
        raise ValueError("Axis outside its range")
    return value


def parse_frame(data):
    values = tuple(axis(data[key], -1) for key in ("lx", "ly", "rx", "ry"))
    triggers = tuple(axis(data[key], 0) for key in ("lt", "rt"))
    buttons = data["buttons"]
    if type(buttons) is not list or len(buttons) > len(BUTTONS):
        raise ValueError("Invalid buttons")
    return (*values, *triggers, sum(BUTTONS[key] for key in set(buttons)))


NEUTRAL = (0, 0, 0, 0, 0, 0, 0)
# Stop stale controls promptly, without invalidating the pairing during Wi-Fi hiccups.
INPUT_TIMEOUT = 0.35
SESSION_TIMEOUT = 600.0


class Output:
    def __init__(self, demo, mode="xbox", device=1, library=None):
        self.mode = "preview" if demo else mode
        self.pad = None
        self.wheel = None
        self.pedals = (0, 0)
        self.last = NEUTRAL
        self.motor_lock = threading.Lock()
        self.motors = (0, 0)
        self.rumble_available = False
        if not demo and mode == "wheel":
            self.wheel = Wheel(device, library)
            self.write(NEUTRAL)
        elif not demo:
            import vgamepad
            self.pad = vgamepad.VX360Gamepad()
            try:
                self.pad.register_notification(callback_function=self._notification)
                self.rumble_available = True
            except Exception as error:
                print(f"Xbox rumble unavailable: {error}", flush=True)

    def _notification(self, client, target, large_motor, small_motor, led, user_data):
        # ViGEm invokes this on its own thread. Never acquire the input lock here.
        with self.motor_lock:
            self.motors = (max(0, min(255, int(large_motor))),
                           max(0, min(255, int(small_motor))))

    def read_motors(self):
        with self.motor_lock:
            return self.motors

    def reset_motors(self):
        with self.motor_lock:
            self.motors = (0, 0)

    def write(self, frame, pedals=(0, 0)):
        if self.wheel:
            self.wheel.write(frame, pedals, BUTTONS.values())
        if self.pad:
            lx, ly, rx, ry, lt, rt, buttons = frame
            report = self.pad.report
            report.wButtons = buttons
            for name, value in zip(("sThumbLX", "sThumbLY", "sThumbRX", "sThumbRY"),
                                   (lx, ly, rx, ry)):
                setattr(report, name, round(value * (32768 if value < 0 else 32767)))
            report.bLeftTrigger = round(lt * 255)
            report.bRightTrigger = round(rt * 255)
            self.pad.update()
        self.last = frame
        self.pedals = pedals

    def close(self):
        if self.wheel:
            self.wheel.close()
        if self.pad and self.rumble_available:
            try:
                self.pad.unregister_notification()
            except Exception:
                pass
        self.pad = None
        self.rumble_available = False
        self.reset_motors()


class Controller:
    def __init__(self, output):
        self.output = output
        self.pin = f"{secrets.randbelow(100000000):08d}"
        self.token = ""
        self.last_seen = 0
        self.next_pair = 0
        self.last_sequence = -1
        self.active = False
        self.udp_port = None
        self.transport = ""
        self.layout = "gamepad"
        self.name = ""
        self.round_trip = 0
        self.error = ""
        self.diagram = []
        self.rumble_values = (0, 0)
        self.rumble_revision = 0
        self.rumble_test_until = 0.0
        self.lock = threading.Lock()

    def feedback(self, now):
        """Build the motor snapshot while holding the controller lock."""
        motors = self.output.read_motors() if self.active else (0, 0)
        if self.active and now < self.rumble_test_until:
            motors = (205, 105)
        if motors != self.rumble_values:
            self.rumble_values = motors
            self.rumble_revision += 1
        return [*motors, self.rumble_revision]

    def test_rumble(self):
        with self.lock:
            if not self.active or not self.token:
                return 409, {"error": "Connect the phone first"}
            self.rumble_test_until = time.monotonic() + 0.55
            return 200, {"ok": True}

    def _pair_locked(self, name, now):
        self.output.write(NEUTRAL)
        self.error = ""
        self.diagram = []
        self.output.reset_motors()
        self.rumble_test_until = 0
        self.name = str(name)[:48]
        self.token = secrets.token_urlsafe(32)
        self.last_seen = now
        self.last_sequence = -1
        self.transport = ""
        self.active = True
        return {"token": self.token, "output": self.output.mode,
                "udp_port": self.udp_port, "rumble_available": self.output.rumble_available,
                "rumble": self.feedback(now)}

    def pair_authorized(self, name):
        # Only called after the relay's cryptographic challenge has been verified.
        with self.lock:
            return self._pair_locked(name, time.monotonic())

    def post(self, route, data, token, transport="HTTP"):
        with self.lock:
            now = time.monotonic()
            if route == "/pair":
                if now < self.next_pair:
                    return 429, {}
                self.next_pair = now + 0.75
                pin = data.get("pin")
                if not isinstance(pin, str) or not pin.isascii() or not hmac.compare_digest(self.pin, pin):
                    return 403, {}
                return 200, self._pair_locked(str(data.get("name", "Phone"))[:48], now)
            if (not self.token or not isinstance(token, str) or not token.isascii()
                    or not hmac.compare_digest(self.token, token)):
                return 401, {}
            if route == "/release":
                self.output.write(NEUTRAL)
                self.active = False
                self.token = ""
                self.rumble_test_until = 0
                self.output.reset_motors()
                return 200, {"rumble": self.feedback(now)}

            sequence = data.get("seq")
            if sequence is not None:
                if type(sequence) is not int or not 0 <= sequence < 2**53:
                    raise ValueError("Invalid sequence")
                if sequence < self.last_sequence or (sequence == self.last_sequence and route != "/suspend"):
                    return 200, {"seq": sequence, "rumble": self.feedback(now)}
            elif route == "/suspend" or self.last_sequence >= 0:
                raise ValueError("Missing sequence")

            if route == "/suspend":
                self.output.write(NEUTRAL)
                self.active = False
                self.rumble_test_until = 0
                self.output.reset_motors()
                self.last_seen = now
                self.last_sequence = sequence
                return 200, {"seq": sequence, "rumble": self.feedback(now)}

            frame = parse_frame(data)
            if self.output.mode == "wheel":
                frame = frame[:4] + (axis(data.get("brake", frame[4]), 0),
                    axis(data.get("throttle", frame[5]), 0), frame[6])
            pedals = tuple(axis(data.get(key, 0), 0) for key in ("clutch", "handbrake"))
            layout = data.get("layout", "gamepad")
            diagram = data.get("diagram")
            if (type(diagram) is list and len(diagram) <= 24 and
                    all(type(item) is list and len(item) == 6 and
                        all(isinstance(label, str) and len(label) <= 22 for label in item[:2]) and
                        all(type(coord) is int and 0 <= coord <= 1000 for coord in item[2:])
                        for item in diagram)):
                self.diagram = diagram
            latency = data.get("rtt", 0)
            if layout in ("gamepad", "drive", "wheel"):
                self.layout = layout
            if type(latency) in (int, float) and 0 <= latency <= 2000:
                self.round_trip = latency
            # Avoid driver work and lock contention when nothing changed.
            if not self.active or frame != self.output.last or pedals != self.output.pedals:
                self.output.write(frame, pedals)
            self.last_seen = now
            self.active = True
            self.transport = transport
            self.error = ""
            if sequence is not None:
                self.last_sequence = sequence
            return 200, {"seq": sequence, "rumble": self.feedback(now)}

    def receive_datagram(self, message):
        """Accept an authenticated, sequenced control frame from the LAN."""
        try:
            packet = json.loads(message)
            if type(packet) is not dict or packet.get("driftlink") != 22:
                return None
            sequence = packet.get("seq")
            if type(sequence) is not int or not 0 <= sequence < 2**53:
                return None
            status, feedback = self.post("/input", packet, packet.get("session"), transport="UDP")
            if status != 200:
                return None  # Invalid tokens do not get a reply.
            return json.dumps({"ack": sequence, "rumble": feedback["rumble"]}, separators=(",", ":")).encode()
        except (ValueError, TypeError, KeyError, OverflowError, UnicodeError):
            return None
        except OSError as error:
            self.error = str(error)
            return None

    def expire(self, now):
        with self.lock:
            if self.token and self.active and now - self.last_seen > INPUT_TIMEOUT:
                try:
                    self.output.write(NEUTRAL)
                except OSError as error:
                    self.error = str(error)
                else:
                    self.active = False
                    self.rumble_test_until = 0
                    self.output.reset_motors()
            if self.token and now - self.last_seen > SESSION_TIMEOUT and not self.active:
                self.token = ""

    def watchdog(self, stop):
        while not stop.wait(0.025):
            self.expire(time.monotonic())


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(3)
        connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        return connection, address


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    assets = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
              "/desk.js": ("desk.js", "text/javascript"), "/relay.js": ("relay.js", "text/javascript"),
              "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
              "/apple-icon.png": ("apple-icon.png", "image/png"),
              "/style.css": ("style.css", "text/css"), "/icon.svg": ("icon.svg", "image/svg+xml")}

    def log_message(self, *_):
        pass

    def send(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self' wss: ws:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def local_dashboard(self):
        return (self.client_address[0] == "127.0.0.1" and
                self.headers.get("Host") in {f"127.0.0.1:{self.server.server_port}",
                                             f"localhost:{self.server.server_port}"})

    def do_GET(self):
        local = self.local_dashboard()
        if local and self.path == "/desktop":
            self.send(200, (ROOT / "web" / "desktop.html").read_bytes(), "text/html; charset=utf-8")
            return
        if local and self.path.startswith("/qr/"):
            from io import BytesIO
            try:
                import qrcode
                from qrcode.image.svg import SvgPathFillImage
                selector = self.path.rsplit("/", 1)[1]
                if selector == "relay":
                    if not self.server.relay:
                        raise IndexError
                    invitation = self.server.relay.invite
                else:
                    index = int(selector)
                    if index < 0:
                        raise IndexError
                    invitation = self.server.urls[index]
                image = qrcode.make(invitation, image_factory=SvgPathFillImage)
                data = BytesIO()
                image.save(data)
                self.send(200, data.getvalue(), "image/svg+xml")
            except (ImportError, IndexError, ValueError):
                self.send(404, b"", "text/plain")
            return
        if local and self.path == "/status":
            with self.server.controller.lock:
                controller = self.server.controller
                payload = {"frame": controller.output.last, "paired": bool(controller.token and controller.active),
                           "session_retained": bool(controller.token), "transport": controller.transport,
                           "pin": controller.pin, "urls": self.server.urls,
                           "demo": controller.output.mode == "preview", "output": controller.output.mode,
                           "pedals": controller.output.pedals, "layout": controller.layout,
                           "name": controller.name, "rtt": controller.round_trip,
                           "error": controller.error, "diagram": controller.diagram,
                           "rumble": controller.feedback(time.monotonic()),
                           "rumble_available": controller.output.rumble_available,
                           "relay_status": self.server.relay.status if self.server.relay else "Off",
                           "relay_invite": self.server.relay.invite if self.server.relay else "",
                           "tailscale_ip": self.server.tailscale_ip}
            self.send(200, json.dumps(payload).encode(), "application/json")
            return
        if self.path not in self.assets:
            self.send(404, b"", "text/plain")
            return
        name, content_type = self.assets[self.path]
        self.send(200, (ROOT / "web" / name).read_bytes(), content_type if content_type == "image/png" else content_type + "; charset=utf-8")

    def do_POST(self):
        if self.path not in ("/pair", "/input", "/release", "/suspend", "/rumble-test"):
            self.send(404, b"{}", "application/json")
            return
        if (ipaddress.ip_address(self.client_address[0]) in ipaddress.ip_network("100.64.0.0/10") and
                (not self.server.tailscale_ip or self.connection.getsockname()[0] != self.server.tailscale_ip)):
            self.close_connection = True
            self.send(403, b"{}", "application/json")
            return
        scheme = "https" if self.server.secure else "http"
        if self.headers.get("Origin") != f"{scheme}://{self.headers.get('Host')}":
            self.close_connection = True
            self.send(403, b"{}", "application/json")
            return
        if self.path == "/rumble-test" and not self.local_dashboard():
            self.close_connection = True
            self.send(403, b"{}", "application/json")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2048 or self.headers.get_content_type() != "application/json":
                self.close_connection = True
                raise ValueError("Invalid body")
            data = json.loads(self.rfile.read(length))
            if type(data) is not dict:
                raise ValueError("Invalid message")
            if self.path == "/rumble-test":
                status, payload = self.server.controller.test_rumble()
            else:
                status, payload = self.server.controller.post(self.path, data, self.headers.get("X-Session", ""))
        except (ValueError, TypeError, KeyError, OverflowError):
            status, payload = 400, {}
        except OSError as error:
            self.server.controller.error = str(error)
            status, payload = 503, {}
        self.send(status, json.dumps(payload).encode(), "application/json")


def tailscale_ip():
    command = shutil.which("tailscale")
    if not command:
        candidate = Path(r"C:\Program Files\Tailscale\tailscale.exe")
        if candidate.is_file():
            command = str(candidate)
    if not command:
        return ""
    try:
        value = subprocess.check_output([command, "ip", "-4"], timeout=2,
                                        stderr=subprocess.DEVNULL, text=True,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).strip().splitlines()[0]
        address = ipaddress.ip_address(value)
        if address in ipaddress.ip_network("100.64.0.0/10"):
            return str(address)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        pass
    return ""


def addresses():
    found = set()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
            found.add(probe.getsockname()[0])
        except OSError:
            pass
    try:
        found.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    return sorted(ip for ip in found if not ip.startswith("127."))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--bind", default="0.0.0.0")
    parser.add_argument("--demo", action="store_true", help="Run without the Windows controller driver")
    parser.add_argument("--mode", choices=("xbox", "wheel"), default="xbox")
    parser.add_argument("--device", type=int, default=1, choices=range(1, 17), metavar="1–16")
    parser.add_argument("--vjoy-dll", type=Path)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--relay-url", default="", help="Trusted HTTPS relay origin")
    parser.add_argument("--parent-pipe", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--cert", type=Path)
    parser.add_argument("--key", type=Path)
    args = parser.parse_args()
    if bool(args.cert) != bool(args.key):
        parser.error("Provide both --cert and --key.")
    with Server((args.bind, args.port), Handler) as server:
        if args.cert:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(args.cert, args.key)
            # Wrap accepted connections so an idle TLS client cannot stall the listener.
            get_request = server.get_request

            def secure_request():
                connection, address = get_request()
                try:
                    return context.wrap_socket(connection, server_side=True,
                                               do_handshake_on_connect=False), address
                except Exception:
                    connection.close()
                    raise

            server.get_request = secure_request
        server.secure = bool(args.cert)
        server.relay = None
        relay_thread = None
        server.tailscale_ip = tailscale_ip()
        stop = threading.Event()
        try:
            server.controller = Controller(Output(args.demo, args.mode, args.device, args.vjoy_dll))
        except Exception as error:
            parser.exit(1, f"Could not open controller output: {error}\nSee README.md for driver setup.\n")
        if args.relay_url:
            try:
                from relay_client import RelayClient
                server.relay = RelayClient(server.controller, args.relay_url, stop)
                relay_thread = threading.Thread(target=server.relay.run, daemon=True)
                relay_thread.start()
            except Exception as error:
                parser.exit(1, f"Could not start relay support: {error}\nRun Setup-Windows.cmd again.\n")
        scheme = "https" if server.secure else "http"
        ips = addresses() if args.bind == "0.0.0.0" else [args.bind]
        if args.bind == "0.0.0.0" and server.tailscale_ip and server.tailscale_ip not in ips:
            ips.append(server.tailscale_ip)
        print("\nDriftlink | " + ("Preview mode" if args.demo else f"{args.mode.upper()} output ready"), flush=True)
        server.urls = [f"{scheme}://{ip}:{server.server_port}" for ip in ips]
        for url in server.urls:
            print(f"Open on your phone: {url}", flush=True)
        if args.bind in {"0.0.0.0", "127.0.0.1"}:
            dashboard = f"{scheme}://127.0.0.1:{server.server_port}/desktop"
            print(f"PC dashboard: {dashboard}", flush=True)
            if not args.no_browser:
                import webbrowser
                threading.Thread(target=webbrowser.open, args=(dashboard,), daemon=True).start()
        print(f"Pairing code: {server.controller.pin}\nKeep this window open. Press Ctrl+C to stop.", flush=True)
        worker = threading.Thread(target=server.controller.watchdog, args=(stop,), daemon=True)
        worker.start()
        def discovery_ready(port):
            server.controller.udp_port = None if server.secure else port

        discovery = threading.Thread(target=listen, args=(stop, server.server_port, server.secure,
            socket.gethostname(), args.bind), kwargs={"report": lambda message: print(message, flush=True),
            "receive_input": None if server.secure else server.controller.receive_datagram,
            "ready": discovery_ready, "overlay": bool(server.tailscale_ip)}, daemon=True)
        discovery.start()
        print("Receiver ready", flush=True)
        if args.parent_pipe:
            import sys

            def watch_parent():
                sys.stdin.buffer.read()
                server.shutdown()

            threading.Thread(target=watch_parent, daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            worker.join()
            if relay_thread: relay_thread.join(timeout=1.5)
            with server.controller.lock:
                server.controller.token = ""
                try:
                    server.controller.output.write(NEUTRAL)
                finally:
                    server.controller.output.close()


if __name__ == "__main__":
    main()
