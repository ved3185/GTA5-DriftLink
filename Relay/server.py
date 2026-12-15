"""Opaque, bounded WebSocket relay. Controller commands remain encrypted."""
import argparse
import asyncio
import json
import re
from pathlib import Path
from aiohttp import web, WSMsgType

MAX_ROOMS = 128
MAX_MESSAGE = 8192
ROOM = re.compile(r"[A-Za-z0-9_-]{22}")
ASSETS = {"/": "index.html", "/app.js": "app.js", "/relay.js": "relay.js",
          "/style.css": "style.css", "/icon.svg": "icon.svg",
          "/manifest.webmanifest": "manifest.webmanifest", "/apple-icon.png": "apple-icon.png"}

async def notify(socket, data):
    if socket is None or socket.closed:
        return
    try:
        await asyncio.wait_for(socket.send_str(data), timeout=.5)
    except (ConnectionError, RuntimeError, asyncio.TimeoutError):
        await socket.close()

def create_app(assets):
    rooms = {}
    app = web.Application(client_max_size=16384)
    app["rooms"] = rooms

    async def asset(request):
        name = ASSETS[request.path]
        result = web.FileResponse(assets / name)
        result.headers.update({
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' wss: ws:",
            "Cache-Control": "no-store",
        })
        return result

    async def relay(request):
        room = request.query.get("room", "")
        role = request.query.get("role", "")
        if not ROOM.fullmatch(room) or role not in ("host", "phone"):
            raise web.HTTPBadRequest()
        origin = request.headers.get("Origin")
        # Native Android's packaged WebView has its own fixed HTTPS origin.
        scheme = request.headers.get("X-Forwarded-Proto", request.scheme)
        if origin and origin not in ("https://driftlink.local", f"{scheme}://{request.host}"):
            raise web.HTTPForbidden()
        if room not in rooms and len(rooms) >= MAX_ROOMS:
            raise web.HTTPServiceUnavailable()
        pair = rooms.setdefault(room, {})
        other_role = "phone" if role == "host" else "host"
        existing = pair.get(role)
        if existing is not None and not existing.closed:
            raise web.HTTPConflict()
        socket = web.WebSocketResponse(heartbeat=12, max_msg_size=MAX_MESSAGE, compress=False)
        pair[role] = socket
        try:
            await socket.prepare(request)
            peer = pair.get(other_role)
            if peer and not peer.closed and peer.prepared:
                await notify(peer, '{"event":"peer-ready"}')
                await notify(socket, '{"event":"peer-ready"}')
            async for message in socket:
                if message.type != WSMsgType.TEXT:
                    continue
                data = message.data
                # No server-side deciphering or controller input processing.
                # Only a compact, base64url encoded ciphertext envelope is accepted.
                if len(data) > MAX_MESSAGE or not re.fullmatch(r"[A-Za-z0-9_-]+", data):
                    continue
                await notify(pair.get(other_role), data)
        finally:
            if pair.get(role) is socket:
                pair.pop(role, None)
                await notify(pair.get(other_role), '{"event":"peer-left"}')
            if not pair and rooms.get(room) is pair:
                rooms.pop(room, None)
        return socket

    for path in ASSETS:
        app.router.add_get(path, asset)
    app.router.add_get("/relay", relay)
    app.router.add_get("/health", lambda _: web.json_response({"ok": True}))
    return app

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--assets", type=Path, default=Path(__file__).resolve().parents[1] / "Windows/web")
    args = parser.parse_args()
    # Terminate TLS with Caddy or another trusted HTTPS reverse proxy in production.
    web.run_app(create_app(args.assets), host=args.bind, port=args.port, access_log=None,
                print=lambda _: None)

if __name__ == "__main__":
    main()
