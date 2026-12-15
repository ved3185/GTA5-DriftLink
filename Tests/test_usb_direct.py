"""USB Direct launcher tests: simulated ADB and actual loopback receiver."""
import json
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import build_opener, ProxyHandler, Request

ROOT = Path(__file__).resolve().parents[1] / "Windows"
sys.path.insert(0, str(ROOT))
import usb_direct as usb


class FakeADB:
    def __init__(self):
        self.serial = "USB-TEST"
        self.ready = True
        self.mappings = {}
        self.calls = []

    def __call__(self, adb, *args, **kwargs):
        self.calls.append(args)
        def result(code=0, out="", error=""):
            return subprocess.CompletedProcess([adb, *args], code, out, error)
        if not self.ready:
            return result(1, error="device offline")
        if args[:2] == ("-d", "get-state"):
            return result(out="device")
        if args[:2] == ("-d", "get-serialno"):
            return result(out=self.serial)
        if args[:2] != ("-s", self.serial):
            return result(1, error="wrong serial")
        command = args[2:]
        if command == ("reverse", "--list"):
            return result(out="\n".join(f"UsbFfs {k} {v}" for k, v in self.mappings.items()))
        if command[:2] == ("reverse", "--no-rebind"):
            key, value = command[2:]
            if key in self.mappings:
                return result(1, error="already mapped")
            self.mappings[key] = value
            return result()
        if command[:2] == ("reverse", "--remove"):
            self.mappings.pop(command[2], None)
            return result()
        if command[:3] == ("shell", "am", "start"):
            return result(out="Starting browser")
        return result(1, error="unexpected command")


class TunnelTests(unittest.TestCase):
    def setUp(self):
        self.adb = FakeADB()
        self.tunnel = usb.ReverseTunnel("adb", self.adb.serial)
        self.patch = patch.object(usb, "adb_call", side_effect=self.adb)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_create_verify_and_remove(self):
        self.assertTrue(self.tunnel.ensure())
        self.assertFalse(self.tunnel.ensure())
        self.assertEqual(self.adb.mappings["tcp:8765"], "tcp:8765")
        self.tunnel.open_phone()
        self.assertIn(("-s","USB-TEST","shell","am","start","-a","android.intent.action.VIEW","-d","http://127.0.0.1:8765/"),self.adb.calls)
        self.tunnel.close()
        self.assertNotIn("tcp:8765",self.adb.mappings)

    def test_restore_after_disconnect(self):
        self.tunnel.ensure()
        self.adb.ready = False
        self.adb.mappings.clear()
        with self.assertRaises(usb.USBError):
            self.tunnel.ensure()
        self.adb.ready = True
        self.assertTrue(self.tunnel.ensure())
        self.tunnel.close()
        self.assertFalse(self.adb.mappings)

    def test_does_not_overwrite_other_mapping(self):
        self.adb.mappings["tcp:8765"] = "tcp:9999"
        with self.assertRaises(usb.USBError):
            self.tunnel.ensure()
        self.tunnel.close()
        self.assertEqual(self.adb.mappings["tcp:8765"],"tcp:9999")

    def test_does_not_remove_preexisting_mapping(self):
        self.adb.mappings["tcp:8765"] = "tcp:8765"
        self.assertFalse(self.tunnel.ensure())
        self.tunnel.close()
        self.assertEqual(self.adb.mappings["tcp:8765"],"tcp:8765")

    def test_rejects_different_usb_phone(self):
        self.adb.serial = "OTHER"
        with self.assertRaises(usb.USBError):
            self.tunnel.ensure()
        self.assertFalse(self.adb.mappings)


class ReceiverTests(unittest.TestCase):
    def test_loopback_pair_input_and_shutdown(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        receiver=usb.Receiver(demo=True,port=port)
        try:
            state=receiver.start()
            origin=f"http://127.0.0.1:{port}"
            self.assertEqual(state["urls"],[origin])
            self.assertTrue(state["demo"])
            opener=build_opener(ProxyHandler({}))
            with opener.open(origin+"/",timeout=2) as response:
                self.assertIn(b"Driftlink",response.read())
            def post(path,data,token=""):
                req=Request(origin+path,data=json.dumps(data).encode(),headers={
                    "Origin":origin,"X-Session":token,"Content-Type":"application/json"},method="POST")
                with opener.open(req,timeout=2) as reply:
                    return json.load(reply)
            token=post("/pair",{"pin":state["pin"],"name":"USB test"})["token"]
            post("/input",{"seq":1,"lx":.35,"ly":0,"rx":0,"ry":0,"lt":0,"rt":.5,"buttons":["a"]},token)
            actual=usb.local_status(port)
            self.assertTrue(actual["paired"])
            self.assertAlmostEqual(actual["frame"][0],.35)
            self.assertEqual(actual["frame"][6],4096)
            time.sleep(.5)
            self.assertEqual(usb.local_status(port)["frame"],[0]*7)
        finally:
            receiver.close()
        self.assertIsNotNone(receiver.child.poll())

    def test_port_in_use_does_not_launch_second_receiver(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            sock.listen()
            receiver=usb.Receiver(demo=True,port=sock.getsockname()[1])
            with self.assertRaisesRegex(usb.USBError,"already in use"):
                receiver.start()
            self.assertIsNone(receiver.child)

if __name__=="__main__":
    unittest.main()
