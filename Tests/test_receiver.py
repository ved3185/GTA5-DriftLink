"""Exercise the real UDP/TCP receiver with packet losses and reordered frames."""
import json
import os
import socket
import subprocess
import sys
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "Windows"
sys.path.insert(0, str(ROOT))

from companion import Controller, Output, INPUT_TIMEOUT, SESSION_TIMEOUT


class ReceiverTests(unittest.TestCase):
    def setUp(self):
        self.controller = Controller(Output(True))
        self.controller.udp_port = 8766
        status, result = self.controller.post("/pair", {"pin": self.controller.pin}, "")
        self.assertEqual(status, 200)
        self.token = result["token"]

    def data(self, seq, steer=.65, buttons=None):
        return {"seq": seq, "lx": steer, "ly": 0, "rx": 0, "ry": 0,
                "lt": 0, "rt": .5, "buttons": buttons or [],
                "driftlink": 22, "session": self.token}

    def send(self, seq, steer=.65):
        message = json.dumps(self.data(seq, steer)).encode()
        return self.controller.receive_datagram(message)

    def test_packet_loss_neutralizes_and_recovers(self):
        self.assertIsNotNone(self.send(0))
        self.assertEqual(self.controller.output.last[0], .65)
        for seq in range(1, 5):
            self.controller.expire(self.controller.last_seen + INPUT_TIMEOUT + .01)
            self.assertFalse(self.controller.active)
            self.assertEqual(self.controller.output.last, (0,)*7)
            self.assertEqual(self.controller.token, self.token)
            self.assertIsNotNone(self.send(seq, -.2))
            self.assertTrue(self.controller.active)
            self.assertEqual(self.controller.output.last[0], -.2)

    def test_reordering_and_duplicate_frames(self):
        self.send(10, .5)
        last_seen = self.controller.last_seen
        self.send(9, -1)
        self.send(10, -1)
        self.assertEqual(self.controller.output.last[0], .5)
        self.assertEqual(self.controller.last_seen, last_seen)
        status, _ = self.controller.post("/input", self.data(11, -.7), self.token)
        self.assertEqual(status, 200)
        self.send(10, 1)
        self.assertEqual(self.controller.output.last[0], -.7)

    def test_suspend_resume_and_release(self):
        self.send(3, .5)
        self.controller.post("/suspend", {"seq": 4}, self.token)
        self.send(3, .8)
        self.assertEqual(self.controller.output.last, (0,)*7)
        self.assertFalse(self.controller.active)
        self.send(5, -.3)
        self.assertTrue(self.controller.active)
        self.controller.post("/release", {}, self.token)
        self.assertIsNone(self.send(6))
        self.assertEqual(self.controller.output.last, (0,)*7)

    def test_expired_and_invalid_session(self):
        message = self.data(0)
        message["session"] = "invalid"
        self.assertIsNone(self.controller.receive_datagram(json.dumps(message).encode()))
        self.controller.expire(self.controller.last_seen + SESSION_TIMEOUT + 1)
        self.assertFalse(self.controller.token)
        self.assertIsNone(self.send(1))

    def test_partial_diagram_and_legacy_client(self):
        data = self.data(0)
        data.pop("seq")
        data["diagram"] = [["A","a",1,2,3,4]]
        self.assertEqual(self.controller.post("/input", data, self.token)[0], 200)
        self.assertEqual(self.controller.diagram[0][0], "A")
        self.send(1)
        self.assertEqual(self.controller.diagram[0][0], "A")

    def test_rumble_feedback_revision(self):
        self.controller.output._notification(None, None, 180, 70, 0, None)
        first = json.loads(self.send(1))["rumble"]
        self.assertEqual(first[:2], [180, 70])
        same = json.loads(self.send(2))["rumble"]
        self.assertEqual(first, same)
        self.controller.output._notification(None, None, 0, 0, 0, None)
        stopped = self.controller.post("/input", self.data(3), self.token)[1]["rumble"]
        self.assertEqual(stopped[:2], [0, 0])
        self.assertGreater(stopped[2], first[2])
        self.controller.output._notification(None, None, 100, 255, 0, None)
        self.assertEqual(json.loads(self.send(4))["rumble"][:2], [100, 255])
        self.controller.expire(self.controller.last_seen + INPUT_TIMEOUT + .01)
        self.assertEqual(self.controller.feedback(time.monotonic())[:2], [0, 0])
        self.assertEqual(json.loads(self.send(5))["rumble"][:2], [0, 0])

    def test_rumble_test_and_release(self):
        self.assertEqual(self.controller.test_rumble()[0], 200)
        self.assertEqual(json.loads(self.send(0))["rumble"][:2], [205, 105])
        self.controller.rumble_test_until = time.monotonic() - .1
        self.assertEqual(json.loads(self.send(1))["rumble"][:2], [0, 0])
        self.controller.test_rumble()
        self.controller.post("/release", {}, self.token)
        self.assertEqual(self.controller.feedback(time.monotonic())[:2], [0, 0])
        self.assertEqual(self.controller.test_rumble()[0], 409)

    def test_invalid_data(self):
        for message in [b'{}', b'[]', b'\xff', b'{"driftlink":22,"seq":true}']:
            self.assertIsNone(self.controller.receive_datagram(message))


class DriverCallbackTests(unittest.TestCase):
    def test_vigem_callback_registration_and_cleanup(self):
        class Pad:
            def register_notification(self, callback_function):
                self.callback = callback_function
            def unregister_notification(self):
                self.unregistered = True
        pad = Pad()
        with patch.dict(sys.modules, {"vgamepad": SimpleNamespace(VX360Gamepad=lambda: pad)}):
            output = Output(False)
            self.assertTrue(output.rumble_available)
            pad.callback(None, None, 201, 99, 1, None)
            self.assertEqual(output.read_motors(), (201, 99))
            output.close()
            self.assertTrue(pad.unregistered)
            self.assertEqual(output.read_motors(), (0, 0))

class NetworkTests(unittest.TestCase):
    def test_lan_transport(self):
        port = 18765
        process = subprocess.Popen([sys.executable, "-u", str(ROOT / "companion.py"), "--demo",
                                    "--port", str(port), "--bind", "127.0.0.1", "--no-browser"],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        base = f"http://127.0.0.1:{port}"

        def status():
            with urllib.request.urlopen(base + "/status", timeout=1) as reply:
                return json.load(reply)

        try:
            deadline = time.monotonic() + 5
            while True:
                try:
                    initial = status()
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(.05)
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                udp.settimeout(.3)
                udp.connect(("127.0.0.1", 8766))
                udp.send(b"DRIFTLINK/2 DISCOVER")
                self.assertEqual(json.loads(udp.recv(512))["port"], port)
                def request(path, data, session=""):
                    req = urllib.request.Request(base + path, json.dumps(data).encode(),
                        {"Origin": base, "Content-Type": "application/json", "X-Session": session})
                    with urllib.request.urlopen(req, timeout=1) as response:
                        return json.load(response)
                paired = request("/pair", {"pin": initial["pin"]})
                self.assertEqual(paired["udp_port"], 8766)
                token = paired["token"]
                frame = {"driftlink":22, "seq":0, "session":token, "lx":.4, "ly":0,
                         "rx":0, "ry":0, "lt":0, "rt":.2, "buttons":["a"]}
                for seq in range(90):
                    frame["seq"] = seq
                    udp.send(json.dumps(frame, separators=(",",":")).encode())
                    self.assertEqual(json.loads(udp.recv(128))["ack"], seq)
                    time.sleep(.008)
                self.assertTrue(status()["paired"])
                self.assertEqual(status()["transport"], "UDP")
                # Four bursts of severe Wi-Fi jitter must not consume pairing.
                for seq in range(90, 94):
                    time.sleep(.42)
                    self.assertFalse(status()["paired"])
                    self.assertTrue(status()["session_retained"])
                    self.assertEqual(status()["frame"], [0]*7)
                    frame["seq"] = seq
                    udp.send(json.dumps(frame).encode())
                    self.assertEqual(json.loads(udp.recv(128))["ack"], seq)
                    self.assertTrue(status()["paired"])
                frame["seq"] = 94
                request("/input", frame, token)
                self.assertEqual(status()["transport"], "HTTP")
                request("/rumble-test", {})
                self.assertEqual(status()["rumble"][:2], [205, 105])
                frame["seq"] = 95
                udp.send(json.dumps(frame).encode())
                ack = json.loads(udp.recv(128))
                self.assertEqual(ack["rumble"][:2], [205, 105])
                request("/suspend", {"seq":95}, token)
                self.assertEqual(status()["rumble"][:2], [0, 0])
                self.assertFalse(status()["paired"])
                frame["seq"] = 96
                udp.send(json.dumps(frame).encode())
                self.assertEqual(json.loads(udp.recv(128))["ack"], 96)
                self.assertTrue(status()["paired"])
                request("/release", {}, token)
                self.assertFalse(status()["session_retained"])
        finally:
            process.terminate()
            process.communicate(timeout=5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
