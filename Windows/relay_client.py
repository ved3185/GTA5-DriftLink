"""Authenticated end-to-end encrypted relay transport for the PC receiver."""
import base64
import json
import secrets
import threading
import time
from urllib.parse import urlsplit

import re

def normalize_url(value):
    parsed = urlsplit(value.strip())
    if (parsed.scheme not in ("https", "http") or not parsed.hostname or
            parsed.username or parsed.password or parsed.query or parsed.fragment or
            parsed.path not in ("", "/")):
        raise ValueError("Enter the HTTPS relay origin, for example https://relay.example.com")
    if parsed.scheme != "https" and parsed.hostname not in ("127.0.0.1", "localhost"):
        raise ValueError("Internet relays require HTTPS")
    # Accessing .port validates malformed ports.
    if parsed.port is not None and not 1 <= parsed.port <= 65535:
        raise ValueError("Invalid relay port")
    return f"{parsed.scheme}://{parsed.netloc}"

def encode(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")

def decode(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Invalid base64url")
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))

class RelayCodec:
    def __init__(self, room, key):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        self.room = room
        self.cipher = AESGCM(key)

    def pack(self, message, sender="host"):
        nonce = secrets.token_bytes(12)
        aad = (self.room + "|" + sender).encode()
        data = json.dumps(message, separators=(",", ":")).encode()
        return encode(nonce + self.cipher.encrypt(nonce, data, aad))

    def unpack(self, packet, sender="phone"):
        from cryptography.exceptions import InvalidTag
        try:
            raw = decode(packet)
            if not 28 <= len(raw) <= 8192:
                return None
            aad = (self.room + "|" + sender).encode()
            data = json.loads(self.cipher.decrypt(raw[:12], raw[12:], aad))
            return data if isinstance(data, dict) else None
        except (InvalidTag, ValueError, TypeError, UnicodeError):
            return None

class RelayClient:
    def __init__(self, controller, url, stopping):
        self.controller = controller
        self.url = normalize_url(url)
        self.room = secrets.token_urlsafe(16)
        key = secrets.token_bytes(32)
        self.codec = RelayCodec(self.room, key)
        self.invite = f"{self.url}/#room={self.room}&key={encode(key)}"
        self.endpoint = ("wss:" if self.url.startswith("https:") else "ws:") + self.url.split(":", 1)[1]
        self.endpoint += f"/relay?room={self.room}&role=host"
        self.stopping = stopping
        self.status = "Connecting"
        self.challenge = None
        self.session = ""

    def stop_input(self):
        if self.session:
            try:
                self.controller.post("/release", {}, self.session, transport="Relay")
            except OSError:
                pass
            self.session = ""
        self.challenge = None

    def run(self):
        from websockets.sync.client import connect
        while not self.stopping.is_set():
            try:
                self.status = "Connecting"
                with connect(self.endpoint, open_timeout=5, close_timeout=.5,
                             ping_interval=10, ping_timeout=6, max_size=8192, compression=None) as socket:
                    self.status = "Waiting for phone"
                    while not self.stopping.is_set():
                        try:
                            raw = socket.recv(timeout=.15)
                        except TimeoutError:
                            continue
                        if not isinstance(raw, str):
                            continue
                        try:
                            event = json.loads(raw) if raw.startswith("{") else None
                        except ValueError:
                            event = None
                        if event and event.get("event") == "peer-ready":
                            self.stop_input()
                            self.challenge = secrets.token_urlsafe(24)
                            socket.send(self.codec.pack({"type":"challenge","challenge":self.challenge}))
                        elif event and event.get("event") == "peer-left":
                            self.stop_input()
                            self.status = "Waiting for phone"
                        else:
                            message = self.codec.unpack(raw)
                            if message is not None:
                                self.handle(socket, message)
            except Exception:
                # Do not log invitations, tokens or any decrypted data.
                self.status = "Reconnecting"
            finally:
                self.stop_input()
            self.stopping.wait(.75)
        self.status = "Stopped"

    def handle(self, socket, message):
        kind = message.get("type")
        if kind == "hello":
            if (self.challenge is None or message.get("challenge") != self.challenge or
                    not isinstance(message.get("phoneChallenge"), str) or
                    not re.fullmatch(r"[A-Za-z0-9_-]{22}", message["phoneChallenge"])):
                return
            self.challenge = None
            paired = self.controller.pair_authorized(str(message.get("name", "Relay phone"))[:48])
            self.session = paired["token"]
            self.status = "Connected"
            socket.send(self.codec.pack({"type":"welcome","phoneChallenge":message["phoneChallenge"],
                                        "session":self.session,"output":paired["output"],
                                        "rumble_available":paired["rumble_available"]}))
            return
        if not self.session or message.get("session") != self.session:
            return
        if kind not in ("input", "suspend", "release"):
            return
        frame = message.get("frame", {})
        if not isinstance(frame, dict) or (kind in ("input", "suspend") and
                (type(frame.get("seq")) is not int or not 0 <= frame["seq"] < 2**53)):
            return
        try:
            code, reply = self.controller.post("/" + kind, frame, self.session, transport="Relay")
        except (ValueError, TypeError, KeyError, OverflowError, OSError):
            return
        if code == 401:
            socket.send(self.codec.pack({"type":"expired","session":self.session}))
            self.session = ""
            return
        if code == 200:
            socket.send(self.codec.pack({"type":"ack","session":self.session,
                                        "seq":frame.get("seq"),"rumble":reply.get("rumble")}))
            if kind == "release":
                self.session = ""
                self.status = "Waiting for phone"
