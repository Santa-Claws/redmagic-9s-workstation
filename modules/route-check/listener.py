#!/usr/bin/env python3
"""Single-use Tiro Route Check listener. No logs of addresses or received data."""
import getpass
import ipaddress
import socket
import sys
import time
import warnings


def peer(value):
    ip = ipaddress.IPv4Address(value)
    if str(ip) != value or ip not in ipaddress.IPv4Network("100.64.0.0/10"):
        raise ValueError()
    return value


def exchange(conn, report):
    end = time.monotonic() + 65
    conn.settimeout(5)
    conn.sendall(b"TRC\x01")
    for expected in range(1, 46):
        left = end - time.monotonic()
        if left <= 0:
            return "Session deadline reached"
        conn.settimeout(min(left, 5))
        frame = bytes([expected])
        if conn.recv(1) != frame:
            return "Session interrupted"
        conn.sendall(frame)
        report(expected)
    return "Sent all 45 echoes"


def serve(server, source, report):
    server.settimeout(45)
    conn, remote = server.accept()
    with conn:
        if remote[0] != source:
            return "Wrong source, stopped"
        server.close()
        return exchange(conn, report)


def main():
    if len(sys.argv) != 1 or not sys.stdin.isatty():
        return "Use a private terminal without arguments"
    warnings.simplefilter("error", getpass.GetPassWarning)
    local = peer(getpass.getpass("Laptop tailnet IPv4 (hidden) "))
    source = peer(getpass.getpass("Phone tailnet IPv4 (hidden) "))
    if local == source:
        raise ValueError()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind((local, 43871))
        server.listen(1)
        print("Ready for one connection for 45 seconds", flush=True)
        return serve(server, source, lambda n: print("Echo", n, flush=True))


if __name__ == "__main__":
    try:
        result = main()
    except (KeyboardInterrupt, EOFError, OSError, ValueError, getpass.GetPassWarning):
        result = "Stopped, check inputs, local binding or timeout"
    print(result)
    sys.exit(0 if result == "Sent all 45 echoes" else 1)
