"""Respond to Driftlink Android discovery on a private IPv4 network."""
import ipaddress
import json
import socket

DISCOVERY_PORT = 8766
QUERY = b"DRIFTLINK/2 DISCOVER"
LOCAL_NETWORKS = tuple(map(ipaddress.ip_network, (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "127.0.0.0/8",
)))


def listen(stop, port, tls, name, bind="0.0.0.0", report=lambda _: None,
           receive_input=None, ready=lambda _: None, overlay=False):
    payload = json.dumps({"driftlink": 2, "port": port, "tls": tls, "name": name[:64]}).encode()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as connection:
            connection.bind((bind, DISCOVERY_PORT))
            connection.settimeout(.1)
            ready(DISCOVERY_PORT)
            while not stop.is_set():
                try:
                    message, peer = connection.recvfrom(65535)
                except socket.timeout:
                    continue
                address = ipaddress.ip_address(peer[0])
                local = any(address in network for network in LOCAL_NETWORKS)
                private_overlay = overlay and address in ipaddress.ip_network("100.64.0.0/10")
                if not local and not private_overlay:
                    continue
                reply = payload if message == QUERY and local else (
                    receive_input(message) if receive_input and len(message) <= 2048 else None)
                if reply:
                    try:
                        connection.sendto(reply, peer)
                    except OSError:
                        # A departing peer cannot take down discovery or other input sessions.
                        pass
    except OSError as error:
        report(f"UDP unavailable ({error}). Use the PC address; HTTP fallback will still work.")
    finally:
        ready(None)
