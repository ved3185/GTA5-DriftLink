"""Windows connection dashboard and controller monitor."""
import ctypes
import json
import queue
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.request import ProxyHandler, build_opener
from companion import BUTTONS

ROOT = Path(__file__).resolve().parent
DARK = "#0c1017"
PANEL = "#15212e"
EDGE = "#385269"
TEXT = "#eaf0f7"
ACCENT = "#7ce1f5"
MUTED = "#9eb6c9"
WARM = "#ffb773"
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
        self.dll = None
        root.title("Driftlink Personal")
        root.geometry("940x566")
        root.minsize(780, 510)
        root.configure(bg=DARK)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", background=DARK, foreground=TEXT, font=("Segoe UI", 10), padding=5)
        style.configure("TButton", background=PANEL, foreground=TEXT, bordercolor=EDGE)
        style.map("TButton", background=[("active", "#253c50")])
        style.configure("Action.TButton", background=ACCENT, foreground=DARK, bordercolor=ACCENT)
        style.map("Action.TButton", background=[("active", "#b2eef8")])
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("Panel.TLabel", background=PANEL, foreground=TEXT)
        style.configure("TCombobox", fieldbackground=PANEL, foreground=TEXT,
                        selectforeground=TEXT, selectbackground=PANEL, arrowcolor=TEXT)
        style.map("TCombobox", fieldbackground=[("readonly", PANEL)], selectbackground=[("readonly", PANEL)])
        body = ttk.Frame(root, padding=16)
        body.pack(fill="both", expand=True)
        heading = ttk.Frame(body)
        heading.pack(fill="x", pady=(0, 9))
        ttk.Label(heading, text="Driftlink", font=("Segoe UI", 24, "bold")).pack(side="left")
        ttk.Label(heading, textvariable=self.status, foreground=ACCENT,
                  wraplength=480).pack(side="right")
        content = ttk.Frame(body)
        content.pack(fill="both", expand=True)
        content.columnconfigure(1, weight=1)
        content.rowconfigure(0, weight=1)
        sidebar = ttk.Frame(content, padding=14, style="Panel.TFrame")
        sidebar.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        def label(text, **options):
            return ttk.Label(sidebar, text=text, style="Panel.TLabel", **options)

        label("Connect", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        label("Select this PC in the Android app", foreground=MUTED).pack(anchor="w")
        label(socket.gethostname(), font=("Segoe UI", 11, "bold")).pack(anchor="w")
        ttk.Label(sidebar, textvariable=self.pin, style="Panel.TLabel", foreground=ACCENT,
                  font=("Consolas", 25, "bold")).pack(anchor="w")
        ttk.Label(sidebar, textvariable=self.addresses, style="Panel.TLabel", foreground=MUTED,
                  wraplength=222).pack(anchor="w")
        ttk.Button(sidebar, text="Copy address", command=self.copy_address).pack(anchor="w", pady=(0, 8))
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
        self.toggle = ttk.Button(sidebar, text="Start receiver", command=self.start_or_stop,
                                 style="Action.TButton")
        self.toggle.pack(fill="x", side="bottom", pady=(7, 0))

        self.mirror = tk.Canvas(content, bg=PANEL, highlightbackground=EDGE, highlightthickness=1)
        self.mirror.grid(row=0, column=1, sticky="nsew")
        self.mirror.bind("<Configure>", lambda _: self.draw())
        tools = ttk.Frame(body)
        tools.pack(fill="x", pady=(10, 0))
        ttk.Button(tools, text="Allow on private LAN", command=self.firewall).pack(side="left")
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
                         else "Waiting for Android")
                self.status.set(value["error"] or f"{value['output'].title()}  ·  {state}")
                self.pin.set(value["pin"])
                self.addresses.set("\n".join(value["urls"]) or "No LAN address found")
                self.draw()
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
        if width < 20 or height < 20:
            return
        data = self.data
        frame = data.get("frame", [0] * 7)
        layout = data.get("layout", "gamepad")
        middle = width / 2
        caption = {"gamepad": "Gamepad", "drive": "Racepad", "wheel": "Wheel"}.get(layout, "Controller")
        canvas.create_text(18, 20, anchor="w", text=caption, fill=TEXT, font=("Segoe UI", 16, "bold"))
        canvas.create_text(width-18, 22, anchor="e",
                           text="Live input" if data.get("paired") else "Awaiting controller",
                           fill=ACCENT if data.get("paired") else MUTED)
        canvas.create_line(18, 40, width-18, 40, fill=EDGE)
        if data.get("paired") and data.get("diagram"):
            self.draw_phone(canvas, data, width, height)
        else:
            radius = min(36, (height - 90) / 5)
            for offset in (-1, 1):
                x = middle + offset * min(114, width / 4)
                y = height * .42
                canvas.create_oval(x-radius, y-radius, x+radius, y+radius, fill="#101b27",
                                   outline=EDGE, width=2)
                canvas.create_oval(x-radius/2, y-radius/2, x+radius/2, y+radius/2,
                                   fill="#243b50", outline="#5c7e95")
            canvas.create_text(middle, height*.63, text="Open Driftlink on your phone to see live input", fill=MUTED)

        clutch, handbrake = data.get("pedals", [0, 0])
        telemetry = (("Brake", frame[4], WARM), ("Throttle", frame[5], ACCENT),
                     ("Clutch", clutch, ACCENT), ("Handbrake", handbrake, WARM))
        gap = 9
        card_width = (width - 36 - 3 * gap) / 4
        for index, (label, value, accent) in enumerate(telemetry):
            left = 18 + index * (card_width + gap)
            top = height - 86
            canvas.create_rectangle(left, top, left + card_width, top + 51, fill="#101c28", outline=EDGE)
            canvas.create_text(left + 7, top + 10, anchor="w", text=label, fill=MUTED)
            canvas.create_text(left + 8, top + 28, anchor="w", text=f"{value:.0%}", fill=TEXT,
                               font=("Consolas", 11, "bold"))
            canvas.create_line(left + 7, top + 43, left + card_width - 7, top + 43, fill=EDGE, width=2)
            if value:
                canvas.create_line(left + 7, top + 43, left + 7 + value * (card_width - 14),
                                   top + 43, fill=accent, width=2)
        pressed = [label for mask, label in BITS.items() if frame[6] & mask]
        canvas.create_text(middle, height-17, fill=ACCENT, text="   ".join(pressed) or "No buttons pressed")

    def draw_phone(self, canvas, data, width, height):
        frame = data["frame"]
        frame_width = min(width - 64, 560)
        frame_height = height - 168
        if frame_height < 35:
            return
        left = (width - frame_width) / 2
        top = 56
        canvas.create_rectangle(left-10, top-7, left+frame_width+10, top+frame_height+7,
                                fill="#101b26", outline=EDGE, width=2)
        clutch, handbrake = data["pedals"]
        values = {"lt": frame[4], "rt": frame[5], "brake": frame[4], "throttle": frame[5],
                  "clutch": clutch, "handbrake": handbrake}
        for label, key, x, y, w, h in data["diagram"]:
            x0, y0 = left + x * frame_width / 1000, top + y * frame_height / 1000
            x1, y1 = x0 + w * frame_width / 1000, y0 + h * frame_height / 1000
            pressed = values.get(key, bool(frame[6] & BUTTONS.get(key, 0)))
            outline = ACCENT if pressed else "#536873"
            if key in ("LS", "RS"):
                mid_x, mid_y = (x0 + x1) / 2, (y0 + y1) / 2
                radius = min(x1-x0, y1-y0) / 2
                canvas.create_oval(mid_x-radius, mid_y-radius, mid_x+radius, mid_y+radius, outline=outline)
                dx, dy = frame[:2] if key == "LS" else frame[2:4]
                px, py = mid_x + dx * radius * .64, mid_y - dy * radius * .64
                canvas.create_oval(px-3, py-3, px+3, py+3, fill=ACCENT, outline="")
            else:
                canvas.create_rectangle(x0, y0, x1, y1, outline=outline, fill="#202e3c")
                if pressed and key in values:
                    canvas.create_rectangle(x0, y1 - (y1-y0) * values[key], x1, y1,
                                            outline="", fill="#326577")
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
                Path(file).write_text("\n".join(["Driftlink Personal 2.2", self.status.get(), *report]), encoding="utf-8")
            except OSError as error:
                messagebox.showerror("Driftlink", str(error))

    def finish(self):
        self.child = None
        self.data = {}
        self.pin.set("—")
        self.addresses.set("—")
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
    window = tk.Tk()
    Desktop(window)
    window.mainloop()
