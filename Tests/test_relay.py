"""Encrypted transport regression tests (no internet or virtual driver needed)."""
import secrets
import sys
import threading
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Windows"))
from companion import Controller, Output
from relay_client import RelayCodec, RelayClient, decode, encode, normalize_url

class Socket:
    def __init__(self): self.messages = []
    def send(self, message): self.messages.append(message)

class RelayTests(unittest.TestCase):
    def test_authenticated_packet(self):
        key = secrets.token_bytes(32)
        codec = RelayCodec("example-room", key)
        message = {"type": "input", "seq": 1}
        packet = codec.pack(message, "phone")
        self.assertEqual(codec.unpack(packet), message)
        self.assertNotEqual(codec.pack(message, "phone"), packet)
        self.assertIsNone(codec.unpack(packet, "host"))
        self.assertIsNone(RelayCodec("other-room", key).unpack(packet))
        self.assertIsNone(RelayCodec("example-room", secrets.token_bytes(32)).unpack(packet))
        damaged = bytearray(decode(packet))
        damaged[-1] ^= 1
        self.assertIsNone(codec.unpack(encode(damaged)))
        self.assertIsNone(codec.unpack("malformed"))

    def test_challenge_sequence_and_disconnect(self):
        controller = Controller(Output(True))
        link = RelayClient(controller, "https://relay.example.com", threading.Event())
        socket = Socket()
        link.challenge = "fresh"
        hello = {"type": "hello", "challenge": "stale", "phoneChallenge": "A"*22}
        link.handle(socket, hello)
        self.assertFalse(controller.token)
        hello["challenge"] = "fresh"
        link.handle(socket, hello)
        token = controller.token
        self.assertTrue(token)
        self.assertEqual(link.codec.unpack(socket.messages[-1], "host")["session"], token)
        link.handle(socket, hello)
        self.assertEqual(controller.token, token)
        frame = {"lx": .5, "ly":0, "rx":0, "ry":0, "lt":0, "rt":0, "buttons":[]}
        message = {"type":"input", "session":token,"frame":frame}
        link.handle(socket,message)
        self.assertEqual(controller.output.last, (0,)*7)
        self.assertEqual(controller.last_sequence, -1)
        frame["seq"] = 10
        link.handle(socket,message)
        self.assertTrue(controller.active)
        frame["lx"] = -.5
        frame["seq"] = 9
        link.handle(socket,message)
        self.assertEqual(controller.output.last[0], .5)
        frame["seq"] = 11
        message["session"] = "bad"
        link.handle(socket,message)
        self.assertEqual(controller.output.last[0], .5)
        link.stop_input()
        self.assertEqual(controller.output.last, (0,)*7)
        self.assertFalse(controller.token)

    def test_url_validation(self):
        self.assertEqual(normalize_url("https://relay.example.com/"), "https://relay.example.com")
        self.assertEqual(normalize_url("http://127.0.0.1:8080"),"http://127.0.0.1:8080")
        for url in ("http://example.com","https://user:pass@example.com","https://example.com/path","https://example.com/#key=x"):
            with self.assertRaises(ValueError): normalize_url(url)

if __name__ == "__main__": unittest.main()
