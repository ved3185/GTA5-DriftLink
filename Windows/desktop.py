"""Windows connection dashboard and controller monitor."""
import ctypes
import json
import queue
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ImportError:
    if __name__ != "__main__":
        raise
    print("Tkinter is unavailable. Switching to the browser dashboard.")
    from bootstrap import start
    raise SystemExit(start(force_browser=True))
from urllib.request import ProxyHandler, Request, build_opener
from companion import BUTTONS

ROOT = Path(__file__).resolve().parent
DARK = "#05091a"
PANEL = "#0d1730"
SURFACE = "#101f40"
EDGE = "#304b80"
TEXT = "#f1f5ff"
ACCENT = "#6bb5ff"
MUTED = "#9aaecf"
GLOW = "#1b4da0"
WARM = "#93a5ff"
BITS = dict(zip((1,2,4,8,16,32,64,128,256,512,4096,8192,16384,32768),
                ("Up", "Down", "Left", "Right", "Menu", "View", "L3", "R3", "LB", "RB", "A", "B", "X", "Y")))


class Desktop:
    def __init__(self, root):
        self.root = root
        self.child = None
        self.updates = queue.Queue()
        self.data = {}
        self.logs = []
        self.mode = tk.StringVar(value="Xbox gamepad")
        self.status = tk.StringVar(value="Receiver stopped")
        self.pin = tk.StringVar(value="—")
        self.addresses = tk.StringVar(value="—")
        self.device = tk.StringVar(value="1")
        self.relay_url = tk.StringVar(value="")
        self.connection_window = None
        self.rumble_hint = tk.StringVar(value="Connect a phone to test vibration")
        self.dll = None
        root.title("Driftlink Personal 3.0.1")
        root.geometry("1070x680")
        root.minsize(900, 640)
        root.configure(bg=DARK)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", background=DARK, foreground=TEXT, font=("Segoe UI", 10), padding=5)
        style.configure("TButton", background=SURFACE, foreground=TEXT, bordercolor=EDGE, lightcolor=EDGE, darkcolor=DARK)
        style.map("TButton", background=[("active", "#1c3c77")], foreground=[("disabled", MUTED)])
        style.configure("Action.TButton", background="#245ed0", foreground=TEXT, bordercolor="#70bdff",
                        lightcolor="#70bdff", darkcolor="#183f94", padding=(10, 9))
        style.map("Action.TButton", background=[("active", "#3477ea")])
        style.configure("Status.TLabel", background=SURFACE, foreground=ACCENT, padding=(12, 8))
        style.configure("Pin.TLabel", background=SURFACE, foreground=ACCENT, padding=(12, 9))
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("Panel.TLabel", background=PANEL, foreground=TEXT)
        style.map("Panel.TLabel", background=[("disabled", PANEL)], foreground=[("disabled", MUTED)])
        style.configure("TCombobox", fieldbackground=PANEL, foreground=TEXT,
                        selectforeground=TEXT, selectbackground=PANEL, arrowcolor=TEXT)
        style.map("TCombobox", fieldbackground=[("disabled", SURFACE), ("readonly", PANEL)],
                  selectbackground=[("readonly", PANEL)], foreground=[("disabled", MUTED)])
        body = ttk.Frame(root, padding=16)
        body.pack(fill="both", expand=True)
        heading = ttk.Frame(body)
        heading.pack(fill="x", pady=(0, 8))
        ttk.Label(heading, text="DRIFT", font=("Segoe UI", 25, "bold"), padding=(0, 5)).pack(side="left")
        ttk.Label(heading, text="LINK", font=("Segoe UI", 25, "bold"), foreground=ACCENT,
                  padding=(0, 5)).pack(side="left")
        ttk.Label(heading, text="3.0.1", foreground=MUTED).pack(side="left", padx=(9, 0))
        ttk.Label(heading, textvariable=self.status, style="Status.TLabel",
                  wraplength=480).pack(side="right")
        tk.Frame(body, bg="#347eff", height=2).pack(fill="x", pady=(0, 13))
        content = ttk.Frame(body)
        content.pack(fill="both", expand=True)
        content.columnconfigure(1, weight=1)
        content.rowconfigure(0, weight=1)
        sidebar = ttk.Frame(content, padding=15, style="Panel.TFrame")
        sidebar.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        def label(text, **options):
            return ttk.Label(sidebar, text=text, style="Panel.TLabel", **options)

        label("Connect", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        label(socket.gethostname(), font=("Segoe UI", 10), foreground=MUTED).pack(anchor="w")
        label("Pairing code", foreground=MUTED).pack(anchor="w", pady=(7, 0))
        ttk.Label(sidebar, textvariable=self.pin, style="Pin.TLabel",
                  font=("Consolas", 24, "bold")).pack(fill="x", pady=(0, 7))
        ttk.Label(sidebar, textvariable=self.addresses, style="Panel.TLabel", foreground=MUTED,
                  wraplength=214).pack(anchor="w")
        ttk.Button(sidebar, text="Copy address", command=self.copy_address).pack(fill="x", pady=(2, 13))
        label("Controller output", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        selector = ttk.Combobox(sidebar, textvariable=self.mode,
                                values=("Xbox gamepad", "vJoy wheel", "Preview"),
                                state="readonly", width=18)
        selector.pack(fill="x")
        wheel_options = ttk.Frame(sidebar, style="Panel.TFrame")
        wheel_options.pack(fill="x", pady=5)
        ttk.Label(wheel_options, text="vJoy ID", style="Panel.TLabel").pack(side="left")
        ttk.Combobox(wheel_options, textvariable=self.device, values=tuple(range(1, 17)),
                     state="readonly", width=3).pack(side="left")
        ttk.Button(wheel_options, text="Select DLL", command=self.choose_dll).pack(side="right")
        selector.bind("<<ComboboxSelected>>", lambda _: self.update_wheel_options(wheel_options))
        self.update_wheel_options(wheel_options)
        tk.Frame(sidebar, bg=EDGE, height=1).pack(fill="x", pady=(8, 8))
        label("Vibration", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Label(sidebar, textvariable=self.rumble_hint, style="Panel.TLabel", foreground=MUTED,
                  wraplength=208).pack(anchor="w")
        self.test_button = ttk.Button(sidebar, text="Test phone rumble", command=self.test_rumble)
        self.test_button.pack(fill="x", pady=(2, 6))
        self.test_button.state(["disabled"])
        self.toggle = ttk.Button(sidebar, text="Start receiver", command=self.start_or_stop,
                                 style="Action.TButton")
        self.toggle.pack(fill="x", side="bottom", before=sidebar.winfo_children()[0], pady=(7, 0))

        self.mirror = tk.Canvas(content, bg=PANEL, highlightbackground="#3d67c4", highlightthickness=1)
        self.mirror.grid(row=0, column=1, sticky="nsew")
        self.mirror.bind("<Configure>", lambda _: self.draw())
        tools = ttk.Frame(body)
        tools.pack(fill="x", side="bottom", before=content, pady=(10, 0))
        ttk.Button(tools, text="Connection options", command=self.connection_options).pack(side="left")
        ttk.Button(tools, text="Allow LAN / VPN", command=self.firewall).pack(side="left", padx=(5, 0))
        ttk.Button(tools, text="Windows controller test", command=self.control_panel).pack(side="left", padx=5)
        ttk.Button(tools, text="Save diagnostics", command=self.save_report).pack(side="right")
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(75, self.poll)

    def update_wheel_options(self, frame):
        state = "!disabled" if self.mode.get() == "vJoy wheel" else "disabled"
        for field in frame.winfo_children():
            field.state([state])

    def copy_address(self):
        urls = self.data.get("urls", [])
        if urls:
            self.root.clipboard_clear()
            self.root.clipboard_append(urls[0])

    def choose_dll(self):
        path = filedialog.askopenfilename(filetypes=[("vJoy SDK", "vJoyInterface.dll")])
        if path:
            self.dll = path

    def start_or_stop(self):
        if self.child is not None:
            self.stop()
            return
        command = [sys.executable, "-u", str(ROOT / "companion.py"), "--no-browser", "--parent-pipe"]
        if self.relay_url.get().strip():
            try:
                from relay_client import normalize_url
                relay_url = normalize_url(self.relay_url.get())
                command.extend(["--relay-url", relay_url])
            except ValueError as error:
                self.status.set(str(error))
                return
        if self.mode.get() == "Preview":
            command.append("--demo")
        if self.mode.get() == "vJoy wheel":
            command.extend(["--mode", "wheel", "--device", self.device.get()])
            if self.dll:
                command.extend(["--vjoy-dll", self.dll])
        try:
            self.child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as error:
            self.status.set(str(error))
            return
        self.logs = []
        self.status.set("Starting receiver…")
        self.toggle.configure(text="Stop receiver")
        threading.Thread(target=self.read_service, args=(self.child,), daemon=True).start()

    def connection_options(self):
        if self.connection_window is not None and self.connection_window.winfo_exists():
            self.connection_window.lift()
            return
        window = tk.Toplevel(self.root)
        self.connection_window = window
        window.title("Driftlink • connections")
        window.configure(bg=DARK)
        window.geometry("550x405")
        window.transient(self.root)
        pane = ttk.Frame(window, padding=16)
        pane.pack(fill="both", expand=True)
        ttk.Label(pane, text="Internet relay", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(pane, text="Enter your trusted HTTPS relay URL before starting the receiver.",
                  wraplength=490).pack(anchor="w", pady=(3, 5))
        entry = ttk.Entry(pane, textvariable=self.relay_url)
        entry.pack(fill="x", pady=(0, 8))
        if self.child:
            entry.state(["disabled"])
        description = tk.StringVar()
        ttk.Label(pane, textvariable=description, foreground=ACCENT, wraplength=490).pack(anchor="w")
        invite = ttk.Button(pane, text="Copy private invitation", command=self.copy_relay_invite)
        invite.pack(anchor="w", pady=(3, 7))
        def open_qr():
            link = self.data.get("relay_invite")
            if not link:
                return
            try:
                import qrcode
                matrix = qrcode.QRCode(border=4)
                matrix.add_data(link)
                matrix.make(fit=True)
                cells = matrix.get_matrix()
                qr = tk.Toplevel(window)
                qr.title("Private phone pairing")
                pixels = tk.PhotoImage(width=len(cells), height=len(cells))
                pixels.put(" ".join("{" + " ".join("black" if bit else "white" for bit in row) + "}" for row in cells))
                photo = pixels.zoom(5, 5)
                label = ttk.Label(qr, image=photo)
                label.image = photo
                label.pack(padx=12, pady=12)
                ttk.Label(qr, text="Scan with your own phone. Keep this invitation private.").pack(padx=12, pady=(0, 12))
            except Exception as error:
                messagebox.showerror("QR unavailable", str(error), parent=window)
        qr_button = ttk.Button(pane, text="Show pairing QR", command=open_qr)
        qr_button.pack(anchor="w", pady=(0, 12))
        ttk.Separator(pane).pack(fill="x")
        ttk.Label(pane, text="Private network / Tailscale", font=("Segoe UI", 14, "bold")).pack(anchor="w", pady=(10, 4))
        vpn = tk.StringVar()
        ttk.Label(pane, textvariable=vpn, wraplength=490).pack(anchor="w")
        ttk.Button(pane, text="Copy detected VPN address", command=self.copy_vpn_address).pack(anchor="w")
        ttk.Button(pane, text="Allow on LAN / Tailscale", command=self.firewall).pack(anchor="w", pady=(4, 0))

        def refresh():
            if not window.winfo_exists():
                return
            description.set("Relay: " + self.data.get("relay_status", "Off") +
                            (" • invitation ready" if self.data.get("relay_invite") else ""))
            enabled = bool(self.data.get("relay_invite"))
            invite.state(["!disabled"] if enabled else ["disabled"])
            qr_button.state(["!disabled"] if enabled else ["disabled"])
            ip = self.data.get("tailscale_ip", "")
            vpn.set("Tailscale address: " + ip if ip else "Start Tailscale on both devices, then start the receiver.")
            entry.state(["disabled"] if self.child else ["!disabled"])
            window.after(300, refresh)
        refresh()

    def copy_relay_invite(self):
        invite = self.data.get("relay_invite", "")
        if invite:
            self.root.clipboard_clear()
            self.root.clipboard_append(invite)

    def copy_vpn_address(self):
        ip = self.data.get("tailscale_ip", "")
        if ip:
            self.root.clipboard_clear()
            self.root.clipboard_append("http://" + ip + ":8765")

    def test_rumble(self):
        process = self.child
        if process is None or not self.data.get("paired"):
            return
        self.rumble_hint.set("Sending vibration test…")
        self.test_button.state(["disabled"])

        def send_test():
            try:
                http = build_opener(ProxyHandler({}))
                url = "http://127.0.0.1:8765/rumble-test"
                request = Request(url, data=b"{}", headers={
                    "Origin": "http://127.0.0.1:8765", "Content-Type": "application/json"})
                with http.open(request, timeout=1.0) as response:
                    json.load(response)
                result = "Test sent to phone"
            except (OSError, ValueError):
                result = "Test failed. Connect the phone."
            self.updates.put((process, "rumble_test", result))

        threading.Thread(target=send_test, daemon=True).start()

    def read_service(self, process):
        def read_log():
            with process.stdout:
                for line in process.stdout:
                    self.updates.put((process, "log", line.strip()))
            self.updates.put((process, "stopped", process.wait()))

        threading.Thread(target=read_log, daemon=True).start()
        http = build_opener(ProxyHandler({}))
        while process.poll() is None:
            try:
                with http.open("http://127.0.0.1:8765/status", timeout=.3) as response:
                    self.updates.put((process, "data", json.load(response)))
            except (OSError, ValueError):
                pass
            time.sleep(.09)

    def poll(self):
        while not self.updates.empty():
            process, kind, value = self.updates.get_nowait()
            if process != self.child:
                continue
            if kind == "data" and "output" in value:
                self.data = value
                state = (f"{value['name']} · {value.get('transport') or 'Online'} · {value['rtt']:.0f} ms" if value["paired"]
                         else "Signal paused · waiting for reconnect" if value.get("session_retained")
                         else "Relay " + value.get("relay_status", "").lower() if value.get("relay_invite")
                         else "Waiting for controller")
                self.status.set(value["error"] or f"{value['output'].title()}  ·  {state}")
                self.pin.set(value["pin"])
                self.addresses.set("\n".join(value["urls"]) or "No LAN address found")
                self.test_button.state(["!disabled"] if value["paired"] else ["disabled"])
                hint = self.rumble_hint.get()
                if not value["paired"]:
                    self.rumble_hint.set("Connect a phone to test vibration")
                elif hint == "Connect a phone to test vibration":
                    self.rumble_hint.set("Xbox game vibration ready" if value.get("rumble_available")
                                         else "Phone vibration test available")
                self.draw()
            elif kind == "rumble_test":
                self.rumble_hint.set(value)
            elif kind == "log" and value:
                self.logs.append(value)
            elif kind == "stopped":
                self.finish()
                if value:
                    detail = next((line for line in reversed(self.logs)
                                   if "Could not" in line or "Error:" in line), "See diagnostics for details.")
                    self.status.set(detail)
        self.root.after(75, self.poll)

    def draw(self):
        canvas = self.mirror
        canvas.delete("all")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if width < 120 or height < 100:
            return
        data = self.data
        frame = data.get("frame", [0] * 7)
        layout = data.get("layout", "gamepad")
        middle = width / 2
        caption = {"gamepad": "Gamepad", "drive": "Racepad", "wheel": "Wheel"}.get(layout, "Controller")
        canvas.create_text(19, 25, anchor="w", text=caption, fill=TEXT, font=("Segoe UI", 17, "bold"))
        canvas.create_oval(width-141, 20, width-132, 29, fill=ACCENT if data.get("paired") else MUTED, outline="")
        canvas.create_text(width-19, 25, anchor="e",
                           text="Live input" if data.get("paired") else "Awaiting controller",
                           fill=ACCENT if data.get("paired") else MUTED)
        canvas.create_line(18, 48, width-18, 48, fill=EDGE)
        for line_y in range(60, int(height-160), 24):
            canvas.create_line(22, line_y, width-22, line_y, fill="#142344")
        if data.get("paired") and data.get("diagram"):
            self.draw_phone(canvas, data, width, height)
        else:
            radius = min(45, (height - 150) / 5)
            y = 60 + (height - 217) / 2
            for offset in (-1, 1):
                x = middle + offset * min(112, width / 4)
                for extra, colour in ((7, "#142e5b"), (5, GLOW), (2, "#3977d5")):
                    canvas.create_oval(x-radius-extra, y-radius-extra, x+radius+extra, y+radius+extra,
                                       outline=colour, width=2)
                canvas.create_oval(x-radius, y-radius, x+radius, y+radius, fill="#0b1833",
                                   outline=ACCENT, width=1)
                canvas.create_oval(x-radius/2, y-radius/2, x+radius/2, y+radius/2,
                                   fill="#294c84", outline="#6ba5fb")
            canvas.create_text(middle, y+radius+31, text="Connect Driftlink on your phone to see live input",
                               fill=MUTED, font=("Segoe UI", 10))

        clutch, handbrake = data.get("pedals", [0, 0])
        telemetry = (("Brake", frame[4], WARM), ("Throttle", frame[5], ACCENT),
                     ("Clutch", clutch, ACCENT), ("Handbrake", handbrake, WARM))
        gap = 9
        card_width = (width - 36 - 3 * gap) / 4
        def meter(left, top, size, label, value, accent):
            canvas.create_rectangle(left, top, left + size, top + 48, fill=SURFACE, outline=EDGE)
            canvas.create_text(left + 7, top + 10, anchor="w", text=label, fill=MUTED,
                               font=("Segoe UI", 9))
            canvas.create_text(left + size-8, top + 27, anchor="e", text=f"{value:.0%}", fill=TEXT,
                               font=("Consolas", 10, "bold"))
            canvas.create_line(left + 7, top + 40, left + size - 7, top + 40, fill=EDGE, width=3)
            if value:
                canvas.create_line(left + 7, top + 40, left + 7 + value * (size - 14),
                                   top + 40, fill=accent, width=3)
        for index, (label, value, accent) in enumerate(telemetry):
            meter(18 + index*(card_width+gap), height-136, card_width, label, value, accent)
        rumble = data.get("rumble", [0, 0, 0])
        motor_width = (width - 36 - gap) / 2
        meter(18, height-80, motor_width, "Deep vibration", rumble[0]/255, ACCENT)
        meter(18+motor_width+gap, height-80, motor_width, "Light vibration", rumble[1]/255, WARM)
        pressed = [label for mask, label in BITS.items() if frame[6] & mask]
        canvas.create_text(middle, height-17, fill=ACCENT if pressed else MUTED,
                           text="   ".join(pressed) or "No buttons pressed")

    def draw_phone(self, canvas, data, width, height):
        frame = data["frame"]
        frame_width = min(width - 64, 680)
        frame_height = height - 220
        if frame_height < 35:
            return
        left = (width - frame_width) / 2
        top = 65
        for grow, colour in ((15, "#142e5b"), (12, GLOW), (9, "#3268c3")):
            canvas.create_rectangle(left-grow, top-grow, left+frame_width+grow, top+frame_height+grow,
                                    outline=colour, width=1)
        canvas.create_rectangle(left-7, top-7, left+frame_width+7, top+frame_height+7,
                                fill="#0a142c", outline=ACCENT if any(data.get("rumble", [0, 0])[:2]) else EDGE, width=1)
        clutch, handbrake = data["pedals"]
        values = {"lt": frame[4], "rt": frame[5], "brake": frame[4], "throttle": frame[5],
                  "clutch": clutch, "handbrake": handbrake}
        for label, key, x, y, w, h in data["diagram"]:
            x0, y0 = left + x * frame_width / 1000, top + y * frame_height / 1000
            x1, y1 = x0 + w * frame_width / 1000, y0 + h * frame_height / 1000
            pressed = values.get(key, bool(frame[6] & BUTTONS.get(key, 0)))
            outline = ACCENT if pressed else "#3c629e"
            if key in ("LS", "RS"):
                mid_x, mid_y = (x0 + x1) / 2, (y0 + y1) / 2
                radius = min(x1-x0, y1-y0) / 2
                canvas.create_oval(mid_x-radius-2, mid_y-radius-2, mid_x+radius+2, mid_y+radius+2,
                                   outline=GLOW, width=2)
                canvas.create_oval(mid_x-radius, mid_y-radius, mid_x+radius, mid_y+radius,
                                   fill="#0a1731", outline=outline, width=2)
                canvas.create_oval(mid_x-radius*.78, mid_y-radius*.78, mid_x+radius*.78, mid_y+radius*.78,
                                   outline="#234b90")
                dx, dy = frame[:2] if key == "LS" else frame[2:4]
                px, py = mid_x + dx * radius * .64, mid_y - dy * radius * .64
                knob = max(3, radius * .28)
                canvas.create_oval(px-knob, py-knob, px+knob, py+knob,
                                   fill="#244b83", outline=ACCENT, width=2)
            elif key in ("a", "b", "x", "y"):
                mid_x, mid_y = (x0+x1)/2, (y0+y1)/2
                radius = min(x1-x0, y1-y0)/2
                canvas.create_oval(mid_x-radius, mid_y-radius, mid_x+radius, mid_y+radius,
                                   fill="#245ed0" if pressed else SURFACE, outline=outline, width=2)
                canvas.create_text(mid_x, mid_y, text=label, fill=TEXT, font=("Segoe UI", 11, "bold"))
            else:
                canvas.create_rectangle(x0, y0, x1, y1, outline=outline, fill="#19315c" if pressed else SURFACE)
                if pressed and key in values:
                    canvas.create_rectangle(x0, y1 - (y1-y0) * values[key], x1, y1,
                                            outline="", fill="#3268c3")
                if key == "steer":
                    label = f"{frame[0]:+.2f}"
                canvas.create_text((x0+x1)/2, (y0+y1)/2, text=label, fill=TEXT, font=("Segoe UI", 8))

    def firewall(self):
        if sys.platform != "win32":
            return
        script = ROOT / "Allow-Private-Network.ps1"
        args = f'-NoProfile -ExecutionPolicy Bypass -File "{script}" "{sys.executable}" "{sys._base_executable}"'
        result = ctypes.windll.shell32.ShellExecuteW(None, "runas", "powershell.exe", args, None, 1)
        if result <= 32:
            self.status.set("Windows did not open the network setup tool.")

    def control_panel(self):
        if sys.platform == "win32":
            subprocess.Popen(["control.exe", "joy.cpl"])

    def save_report(self):
        file = filedialog.asksaveasfilename(defaultextension=".txt", initialfile="Driftlink_Diagnostics.txt")
        if file:
            report = [line for line in self.logs if not line.startswith("Pairing code:")]
            try:
                Path(file).write_text("\n".join(["Driftlink Personal 3.0.1", self.status.get(), *report]), encoding="utf-8")
            except OSError as error:
                messagebox.showerror("Driftlink", str(error))

    def finish(self):
        self.child = None
        self.data = {}
        self.pin.set("—")
        self.addresses.set("—")
        self.rumble_hint.set("Connect a phone to test vibration")
        self.test_button.state(["disabled"])
        self.status.set("Receiver stopped")
        self.toggle.configure(text="Start receiver")
        self.draw()

    def stop(self):
        try:
            self.child.stdin.close()
            self.child.wait(timeout=1.8)
        except subprocess.TimeoutExpired:
            self.child.terminate()
        finally:
            self.finish()

    def close(self):
        if self.child is not None:
            self.stop()
        self.root.destroy()


if __name__ == "__main__":
    try:
        window = tk.Tk()
    except tk.TclError as error:
        print("Tkinter could not open a window:", error)
        from bootstrap import start
        raise SystemExit(start(force_browser=True))
    Desktop(window)
    window.mainloop()
