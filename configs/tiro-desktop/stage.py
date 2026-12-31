"""Offer one fixed helper to the app's internal shell over USB for 90 seconds."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import secrets
import signal
import subprocess
import time


def main():
    def interrupted(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=["guest-links.sh", "mobile.sh", "devcheck"])
    name = parser.parse_args().name
    data = Path(__file__).with_name(name).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    route = "/" + secrets.token_hex(16)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path != route:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            self.server.sent = True

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.sent = False
        port = server.server_port
        endpoint = f"tcp:{port}"
        adb = ["adb", "-d", "reverse"]
        subprocess.run(adb + ["--no-rebind", endpoint, endpoint], stdout=subprocess.DEVNULL, check=True, timeout=10)
        try:
            print("Paste in the Tiro Desktop Android shell at its home prompt.")
            print(f"(set -eC; test ! -L {name}; curl --noproxy '*' -fsS --max-time 10 "
                  f"http://127.0.0.1:{port}{route} > {name}; "
                  f"echo '{digest}  {name}' | sha256sum -c -)", flush=True)
            deadline = time.monotonic() + 90
            server.timeout = 1
            while not server.sent and time.monotonic() < deadline:
                server.handle_request()
            if not server.sent:
                raise SystemExit("Transfer timed out")
            print("Sent. Confirm the checksum in the phone shell.")
        finally:
            subprocess.run(adb + ["--remove", endpoint], check=True, timeout=10)


if __name__ == "__main__":
    main()
