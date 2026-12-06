#!/usr/bin/env python3
"""Verify one authorized, username/password SOCKS5 TCP endpoint."""

from __future__ import annotations

import argparse
import getpass
import http.client
import ipaddress
import secrets
import socket
import ssl
import struct
import sys
import warnings


EXIT_IP_HOST = "api.ipify.org"
TIMEOUT = 8


class ProbeError(RuntimeError):
    """An acceptance check failed or could not be confirmed."""


def receive_exact(peer: socket.socket, size: int) -> bytes:
    received = bytearray()
    while len(received) < size:
        chunk = peer.recv(size - len(received))
        if not chunk:
            raise ProbeError("SOCKS5 peer closed the connection before a complete reply")
        received.extend(chunk)
    return bytes(received)


def sized(data: bytes, field: str) -> bytes:
    if not 1 <= len(data) <= 255:
        raise ProbeError(f"{field} must contain 1–255 bytes")
    return bytes([len(data)]) + data


def authenticate(peer: socket.socket, username: str, password: str) -> bool:
    request = b"\x01" + sized(username.encode(), "username") + sized(password.encode(), "password")
    peer.sendall(b"\x05\x01\x02")
    if receive_exact(peer, 2) != b"\x05\x02":
        raise ProbeError("SOCKS5 peer did not select username/password authentication")
    peer.sendall(request)
    version, status = receive_exact(peer, 2)
    if version != 1:
        raise ProbeError("Unexpected SOCKS5 username/password reply version")
    return status == 0


def connect_reply(peer: socket.socket, target: str | ipaddress.IPv4Address, port: int) -> int:
    if isinstance(target, ipaddress.IPv4Address):
        address = b"\x01" + target.packed
    else:
        address = b"\x03" + sized(target.encode("idna"), "destination name")
    peer.sendall(b"\x05\x01\x00" + address + struct.pack("!H", port))

    version, status, reserved, address_type = receive_exact(peer, 4)
    if version != 5 or reserved != 0:
        raise ProbeError("Unexpected SOCKS5 CONNECT reply header")
    if address_type == 3:
        address_size = receive_exact(peer, 1)[0]
    else:
        address_size = {1: 4, 4: 16}.get(address_type, 0)
    if not address_size:
        raise ProbeError("Invalid SOCKS5 CONNECT reply address")
    receive_exact(peer, address_size + 2)
    return status


def https_exit_ip(peer: socket.socket) -> ipaddress.IPv4Address:
    context = ssl.create_default_context()
    with context.wrap_socket(peer, server_hostname=EXIT_IP_HOST) as tls:
        request = f"GET / HTTP/1.1\r\nHost: {EXIT_IP_HOST}\r\nConnection: close\r\n\r\n"
        tls.sendall(request.encode("ascii"))
        with http.client.HTTPResponse(tls) as response:
            response.begin()
            if response.status != 200:
                raise ProbeError(f"HTTPS exit check received HTTP {response.status}")
            return ipaddress.IPv4Address(response.read(64).decode("ascii").strip())


def reject_credentials(endpoint: tuple[str, int], username: str, password: str) -> str:
    with socket.create_connection(endpoint, timeout=TIMEOUT) as peer:
        if not authenticate(peer, username, password):
            return "username/password stage"
        status = connect_reply(peer, EXIT_IP_HOST, 443)
    if status == 2:
        return "CONNECT rule"
    if status == 0:
        raise ProbeError("Invalid credentials established a CONNECT tunnel")
    raise ProbeError(f"Invalid credentials not conclusively rejected (CONNECT status 0x{status:02x})")


def verify(
    endpoint: tuple[str, int],
    username: str,
    password: str,
    expected_ip: ipaddress.IPv4Address,
    former_username: str | None,
    check_private: bool,
) -> None:
    with socket.create_connection(endpoint, timeout=TIMEOUT) as peer:
        if not authenticate(peer, username, password):
            raise ProbeError("Valid credentials were rejected during username/password authentication")
        status = connect_reply(peer, EXIT_IP_HOST, 443)
        if status:
            raise ProbeError(f"Valid credentials received CONNECT status 0x{status:02x}")
        observed_ip = https_exit_ip(peer)
    if observed_ip != expected_ip:
        raise ProbeError(f"Expected IPv4 exit {expected_ip}, observed {observed_ip}")
    print(f"HTTPS 200, IPv4 exit {observed_ip}", flush=True)

    with socket.create_connection(endpoint, timeout=TIMEOUT) as peer:
        peer.sendall(b"\x05\x01\x00")
        if receive_exact(peer, 2) != b"\x05\xff":
            raise ProbeError("SOCKS5 peer did not explicitly reject an anonymous method offer")
    print("Anonymous method rejected", flush=True)

    wrong_password = secrets.token_urlsafe(24)
    stage = reject_credentials(endpoint, username, wrong_password)
    print(f"Wrong password rejected at {stage}", flush=True)
    if former_username:
        stage = reject_credentials(endpoint, former_username, password)
        print(f"Former username with original password rejected at {stage}", flush=True)

    if check_private:
        for target in (ipaddress.IPv4Address("127.0.0.1"), "localhost"):
            with socket.create_connection(endpoint, timeout=TIMEOUT) as peer:
                if not authenticate(peer, username, password):
                    raise ProbeError("Valid credentials were rejected before the loopback check")
                if connect_reply(peer, target, 22) != 2:
                    raise ProbeError(f"Proxy did not explicitly block CONNECT to {target}")
            print(f"Loopback CONNECT rule rejected {target}", flush=True)


def read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            return getpass.getpass("SOCKS5 password: ")
        except getpass.GetPassWarning as exc:
            raise ProbeError("A private terminal or --password-stdin is required") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", help="Authorized SOCKS5 hostname or IP")
    parser.add_argument("port", type=int)
    parser.add_argument("username")
    parser.add_argument("expected_ipv4", type=ipaddress.IPv4Address)
    parser.add_argument("--password-stdin", action="store_true")
    parser.add_argument("--former-username")
    parser.add_argument("--check-private", action="store_true", help="Require CONNECT denial for loopback")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if args.former_username == args.username:
        parser.error("former username must differ from the current username")

    try:
        password = read_password(args.password_stdin)
        sized(password.encode(), "password")
        sized(args.username.encode(), "username")
        if args.former_username:
            sized(args.former_username.encode(), "former username")
        verify(
            (args.host, args.port), args.username, password, args.expected_ipv4,
            args.former_username, args.check_private,
        )
    except (ProbeError, OSError, EOFError, ValueError, http.client.HTTPException) as exc:
        print(f"SOCKS5 probe failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
