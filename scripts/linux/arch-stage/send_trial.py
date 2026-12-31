"""Stream a local trial export to one USB-connected Tiro Desktop shell."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import secrets
import shutil
import signal
import subprocess
import time


def filename(profile, lab, ctl, proof=False):
    if proof:
        return "keyproof"
    if profile:
        return "trial-profile.sh"
    if lab:
        return "labcheck"
    if ctl:
        return "trialctl"
    return "tirolab.tar.xz"


def command(port, route, digest, profile=False, lab=False, ctl=False, proof=False):
    name = filename(profile, lab, ctl, proof)
    return (f"(set -eC; cd ~; f={name}; test ! -e $f; test ! -L $f; "
            f"curl --noproxy 127.0.0.1 -fsS --max-time 600 http://127.0.0.1:{port}{route} > $f; "
            f'echo "{digest}  $f" | sha256sum -c -)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    helper = parser.add_mutually_exclusive_group()
    helper.add_argument("--lab", action="store_true", help="Send only the session checks")
    helper.add_argument("--profile", action="store_true", help="Send only the profile helper")
    helper.add_argument("--ctl", action="store_true", help="Send the trial session controller")
    helper.add_argument("--proof", action="store_true", help="Send a generated offline verification test")
    args = parser.parse_args()
    name = filename(args.profile, args.lab, args.ctl, args.proof)
    archive = name == "tirolab.tar.xz"
    path = args.work / name if archive or args.proof else Path(__file__).with_name(name)
    if path.is_symlink() or not path.is_file() or ((archive or args.proof) and path.stat().st_mode & 0o077):
        parser.error("Expected a private regular file")
    route = "/" + secrets.token_hex(24)

    def interrupted(signum, frame):
        raise SystemExit(128 + signum)

    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, interrupted)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def setup(self):
            self.request.settimeout(10)
            super().setup()

        def do_GET(self):
            if self.path != route:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Length", str(size))
            self.end_headers()
            src.seek(0)
            shutil.copyfileobj(src, self.wfile, 1024 * 1024)
            self.server.sent = True

    with path.open("rb") as src, HTTPServer(("127.0.0.1", 0), Handler) as server:
        digest = hashlib.file_digest(src, "sha256").hexdigest()
        size = src.seek(0, 2)
        port = server.server_port
        endpoint = f"tcp:{port}"
        adb = ["adb", "-d", "reverse"]
        server.timeout = 1
        server.sent = False
        subprocess.run(adb + ["--no-rebind", endpoint, endpoint],
                       check=True, timeout=10, stdout=subprocess.DEVNULL)
        try:
            print(command(port, route, digest, args.profile, args.lab, args.ctl, args.proof), flush=True)
            deadline = time.monotonic() + 90
            while not server.sent and time.monotonic() < deadline:
                server.handle_request()
            if not server.sent:
                raise SystemExit("Transfer timed out")
            print("Sent. Check the digest result before import.")
        finally:
            subprocess.run(adb + ["--remove", endpoint], check=True, timeout=10)


if __name__ == "__main__":
    main()
