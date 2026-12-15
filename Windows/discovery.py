"""Respond to Driftlink Android discovery on a private IPv4 network."""
import ipaddress
import json
import socket

DISCOVERY_PORT = 8766
QUERY = b"DRIFTLINK/2 DISCOVER"
LOCAL_NETWORKS = tuple(map(ipaddress.ip_network, (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "127.0.0.0/8",
)))


def listen(stop, port, tls, name, bind="0.0.0.0", report=lambda _: None):
    payload = json.dumps({"driftlink": 2, "port": port, "tls": tls, "name": name[:64]}).encode()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as connection:
            connection.bind((bind, DISCOVERY_PORT))
            connection.settimeout(.25)
            while not stop.is_set():
                try:
                    message, peer = connection.recvfrom(64)
                except socket.timeout:
                    continue
                if message == QUERY and any(ipaddress.ip_address(peer[0]) in network for network in LOCAL_NETWORKS):
                    connection.sendto(payload, peer)
    except OSError as error:
        report(f"Automatic discovery unavailable ({error}). Use the PC address.")
