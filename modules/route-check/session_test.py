"""Exercise Java against a disposable loopback-only Python fixture."""
from concurrent.futures import ThreadPoolExecutor
import socket
import subprocess
import sys
import time

from listener import peer, serve


def fixture(server, case):
    if case in ("ok", "wrong source"):
        sent = []
        status = serve(server, "127.0.0.1" if case == "ok" else "127.0.0.2", sent.append)
        if case == "ok":
            assert status == "Sent all 45 echoes" and sent == list(range(1, 46))
        else:
            assert status == "Wrong source, stopped" and not sent
        return
    conn, _ = server.accept()
    with conn:
        conn.settimeout(3)
        if case == "wrong greeting":
            conn.sendall(b"X")
            assert conn.recv(1) == b""
            return
        conn.sendall(b"TRC\x01")
        assert conn.recv(1) == b"\x01"
        if case == "bad echo":
            conn.sendall(b"\x02")
            return
        conn.sendall(b"\x01")
        if case in ("cancel", "deadline"):
            assert conn.recv(1) == b""
            return
        assert conn.recv(1) == b"\x02"
        if case == "stall":
            time.sleep(1)
        # Closing now simulates a lost session after one successful heartbeat.


def run(case, result, count):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        server.settimeout(4)
        port = str(server.getsockname()[1])
        with ThreadPoolExecutor(max_workers=1) as worker:
            f = worker.submit(fixture, server, case)
            subprocess.run(["java", "-cp", sys.argv[1], "org.redmagicworkstation.routecheck.SessionTest",
                            port, result, str(count), case], check=True, timeout=7)
            f.result()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Tests require assertions")
    for bad in ("localhost", "::1", "127.0.0.1", "0.0.0.0", "100.63.255.255", "100.128.0.0",
                "100.064.0.1", "100.64.0.1:22", "100.64.0.1\n"):
        try:
            peer(bad)
        except ValueError:
            continue
        raise AssertionError("Invalid address accepted")
    assert peer("100.64.0.0") and peer("100.127.255.255")
    run("ok", "Complete, 45 replies", 45)
    run("wrong source", "Wrong or missing listener", 0)
    run("wrong greeting", "Wrong or missing listener", 0)
    run("bad echo", "Unexpected reply after 0", 0)
    run("deadline", "Inconclusive, deadline reached", 1)
    run("cancel", "Stopped", 1)
    run("drop", "Connection lost after 1 replies", 1)
    run("stall", "Timed out after 1 replies", 1)
    print("PASS connected session loopback checks")
