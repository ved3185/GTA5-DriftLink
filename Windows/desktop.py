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
DARK = "#10151d"
PANEL = "#1c2732"
TEXT = "#eef3ed"
GREEN = "#baf75a"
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
        root.geometry("710x540")
        root.minsize(570, 495)
        root.configure(bg=DARK)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", background=DARK, foreground=TEXT, padding=5)
        style.configure("TButton", background=PANEL, foreground=TEXT)
        style.map("TButton", background=[("active", "#324653")])
        style.configure("TCombobox", fieldbackground=PANEL, foreground=TEXT,
                        selectforeground=TEXT, selectbackground=PANEL, arrowcolor=TEXT)
        style.map("TCombobox", fieldbackground=[("readonly", PANEL)], selectbackground=[("readonly", PANEL)])
        body = ttk.Frame(root, padding=15)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Driftlink Personal", font=("Segoe UI", 22, "bold")).pack(anchor="w")
        ttk.Label(body, textvariable=self.status, foreground=GREEN, wraplength=650).pack(anchor="w")
        bar = ttk.Frame(body)
        bar.pack(fill="x", pady=5)
        ttk.Combobox(bar, textvariable=self.mode, values=("Xbox gamepad", "vJoy wheel", "Preview"),
                     state="readonly", width=16).pack(side="left")
        ttk.Label(bar, text="vJoy ID").pack(side="left", padx=(8, 0))
        ttk.Combobox(bar, textvariable=self.device, values=tuple(range(1, 17)),
                     state="readonly", width=3).pack(side="left")
        ttk.Button(bar, text="Select DLL", command=self.choose_dll).pack(side="left", padx=3)
        self.toggle = ttk.Button(bar, text="Start receiver", command=self.start_or_stop)
        self.toggle.pack(side="right")
        ttk.Label(body, text="Android  →  Connect  →  Find my PC", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        ttk.Label(body, text=f"PC name  {socket.gethostname()}").pack(anchor="w")
        ttk.Label(body, textvariable=self.pin, font=("Consolas", 23, "bold"), foreground=GREEN).pack(anchor="w")
        ttk.Label(body, textvariable=self.addresses, wraplength=550).pack(anchor="w")
        self.mirror = tk.Canvas(body, bg=PANEL, highlightthickness=0, height=175)
        self.mirror.pack(fill="both", expand=True, pady=8)
        self.mirror.bind("<Configure>", lambda _: self.draw())
        tools = ttk.Frame(body)
        tools.pack(fill="x")
        ttk.Button(tools, text="Allow on private LAN", command=self.firewall).pack(side="left")
        ttk.Button(tools, text="Windows controller test", command=self.control_panel).pack(side="left", padx=5)
        ttk.Button(tools, text="Save diagnostics", command=self.save_report).pack(side="right")
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(75, self.poll)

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
                state = f"{value['name']} connected  ·  {value['rtt']:.0f} ms" if value["paired"] else "Waiting for Android"
                self.status.set(value["error"] or f"{value['output'].title()}  ·  {state}")
                self.pin.set(value["pin"])
                self.addresses.set("Manual address  " + "  ·  ".join(value["urls"]))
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
        canvas.create_text(14, 15, anchor="w", text=layout.title() + "  ·  Live input", fill=TEXT)
        radius = min(36, (height - 45) / 4)
        y = height * .47
        if data.get("paired") and data.get("diagram"):
            self.draw_phone(canvas, data, width, height)
        elif layout == "gamepad":
            for index in range(2):
                x = middle + (-1 if index == 0 else 1) * min(110, width / 4)
                canvas.create_oval(x-radius, y-radius, x+radius, y+radius, outline="#79919a", width=2)
                dx, dy = frame[index*2:index*2+2]
                px, py = x + dx * radius * .72, y - dy * radius * .72
                canvas.create_oval(px-6, py-6, px+6, py+6, fill=GREEN, outline="")
        else:
            canvas.create_line(middle-110, y, middle+110, y, fill="#79919a", width=4)
            x = middle + frame[0] * 110
            canvas.create_oval(x-6, y-6, x+6, y+6, fill=GREEN, outline="")
            canvas.create_text(middle, y-17, text=f"Steering {frame[0]:+.2f}", fill=TEXT)
        clutch, handbrake = data.get("pedals", [0, 0])
        pressed = [label for mask, label in BITS.items() if frame[6] & mask]
        canvas.create_text(middle, height*.81, fill=TEXT, text=
            f"Brake {frame[4]:.0%}   Throttle {frame[5]:.0%}   Clutch {clutch:.0%}   Handbrake {handbrake:.0%}")
        canvas.create_text(middle, height*.94, fill=GREEN, text="   ".join(pressed) or "No buttons pressed")

    def draw_phone(self, canvas, data, width, height):
        frame = data["frame"]
        frame_width = min(width - 36, 460)
        frame_height = height * .59
        left = (width - frame_width) / 2
        top = 26
        clutch, handbrake = data["pedals"]
        values = {"lt": frame[4], "rt": frame[5], "brake": frame[4], "throttle": frame[5],
                  "clutch": clutch, "handbrake": handbrake}
        for label, key, x, y, w, h in data["diagram"]:
            x0, y0 = left + x * frame_width / 1000, top + y * frame_height / 1000
            x1, y1 = x0 + w * frame_width / 1000, y0 + h * frame_height / 1000
            pressed = values.get(key, bool(frame[6] & BUTTONS.get(key, 0)))
            outline = GREEN if pressed else "#536873"
            if key in ("LS", "RS"):
                mid_x, mid_y = (x0 + x1) / 2, (y0 + y1) / 2
                radius = min(x1-x0, y1-y0) / 2
                canvas.create_oval(mid_x-radius, mid_y-radius, mid_x+radius, mid_y+radius, outline=outline)
                dx, dy = frame[:2] if key == "LS" else frame[2:4]
                px, py = mid_x + dx * radius * .64, mid_y - dy * radius * .64
                canvas.create_oval(px-3, py-3, px+3, py+3, fill=GREEN, outline="")
            else:
                canvas.create_rectangle(x0, y0, x1, y1, outline=outline)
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
                Path(file).write_text("\n".join(["Driftlink Personal 2.0", self.status.get(), *report]), encoding="utf-8")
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
