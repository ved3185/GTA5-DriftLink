"""Optional independent-axis DirectInput output through the vJoy SDK."""
import ctypes
import os
from pathlib import Path


class Wheel:
    axes = (0x30, 0x31, 0x32, 0x33, 0x34)

    def __init__(self, device, library=None):
        self.device = device
        self.claimed = False
        if library is None:
            program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
            possibilities = [program_files / "vJoy" / "x64" / "vJoyInterface.dll",
                             program_files / "vJoy" / "vJoyInterface.dll"]
            library = next((path for path in possibilities if path.is_file()), None)
        if library is None:
            raise RuntimeError("Install vJoy or specify the path to vJoyInterface.dll.")
        library = Path(library).resolve()
        self.api = ctypes.CDLL(str(library))
        I = ctypes.c_int
        U = ctypes.c_uint
        L = ctypes.c_long
        B = ctypes.c_ubyte
        for name, args, result in [
            ("vJoyEnabled", (), I), ("AcquireVJD", (U,), I), ("RelinquishVJD", (U,), None),
            ("GetVJDAxisExist", (U, U), I), ("GetVJDAxisMin", (U, U, ctypes.POINTER(L)), I),
            ("GetVJDAxisMax", (U, U, ctypes.POINTER(L)), I), ("GetVJDButtonNumber", (U,), I),
            ("ResetVJD", (U,), I), ("SetAxis", (L, U, U), I), ("SetBtn", (I, U, B), I),
        ]:
            function = getattr(self.api, name)
            function.argtypes = args
            function.restype = result
        if not self.api.vJoyEnabled() or not self.api.AcquireVJD(device):
            raise RuntimeError(f"Cannot acquire vJoy device {device}. Check Configure vJoy and close other feeders.")
        self.claimed = True
        try:
            self.ranges = []
            for axis in self.axes:
                low, high = L(), L()
                if not (self.api.GetVJDAxisExist(device, axis) and
                        self.api.GetVJDAxisMin(device, axis, ctypes.byref(low)) and
                        self.api.GetVJDAxisMax(device, axis, ctypes.byref(high))):
                    raise RuntimeError("Enable X, Y, Z, Rx and Ry in Configure vJoy.")
                self.ranges.append((low.value, high.value))
            if self.api.GetVJDButtonNumber(device) < 14:
                raise RuntimeError("Configure at least 14 buttons for this vJoy device.")
            self.api.ResetVJD(device)
            self.last = None
        except Exception:
            self.close()
            raise

    def write(self, frame, pedals, bits):
        lx, _, _, _, brake, throttle, buttons = frame
        clutch, handbrake = pedals
        values = ((lx + 1) / 2, throttle, brake, clutch, handbrake)
        previous, old_buttons = self.last if self.last else ((None,) * 5, 0)
        for axis, value, old, (low, high) in zip(self.axes, values, previous, self.ranges):
            if old != value and not self.api.SetAxis(round(low + value * (high - low)), self.device, axis):
                raise OSError("vJoy rejected an axis update")
        changed = buttons ^ old_buttons
        for index, mask in enumerate(bits, 1):
            if changed & mask and not self.api.SetBtn(bool(buttons & mask), self.device, index):
                raise OSError("vJoy rejected a button update")
        self.last = (values, buttons)

    def close(self):
        if self.claimed:
            self.api.RelinquishVJD(self.device)
            self.claimed = False
