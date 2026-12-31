"""Offer one fixed helper to the app's internal shell over USB for 90 seconds."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import secrets
import signal
import subprocess
import time


def ssh_client(audit):
    """Verify the pinned Arch Linux ARM package before extracting just the client."""
    package = audit.resolve() / "stage/packages/openssh-10.6p2-1-aarch64.pkg.tar.xz"
    ring = audit.resolve() / "keyring.gpg"
    signature = Path(str(package) + ".sig")
    for path, digest in (
        (ring, "9403f923eed777ba0896a0b225e1522d3a7625234694c753ae26b27c29672aae"),
        (package, "4f908f0381e4cabe1f5ae2e06bf879a8618799a1ce7c3c8da3ee3d869dd7de58"),
        (signature, "c7e840730ad561075adb2e09c1eeae19cd1c3b8173defed156713f26c35b97cd"),
    ):
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"Unexpected digest for {path.name}")
    status = subprocess.check_output(
        ["gpgv", "--keyring", ring, "--status-fd", "1", signature, package], text=True)
    if not any(line.startswith("[GNUPG:] VALIDSIG 68B3537F39A313B3E574D06777193F152BDBE6A6 ")
               for line in status.splitlines()):
        raise SystemExit("Unexpected signer")
    data = subprocess.check_output(["bsdtar", "-xOf", package, "usr/bin/ssh"])
    if hashlib.sha256(data).hexdigest() != "c1cc45e895363b9022bb7dcc3dcca4982eed7cef269c2607a09b949b6256e3ae":
        raise SystemExit("Unexpected SSH binary")
    return data


def main():
    def interrupted(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=["basecheck", "preview", "webcheck", "dbcheck", "bundles.sh", "guest-links.sh", "mobile.sh", "devcheck", "tiro-ssh", "tools.tar", "npm.tar", "build.tar"])
    parser.add_argument("--audit", type=Path, help="Verified Arch ARM audit directory for package transfers")
    args = parser.parse_args()
    name = args.name
    if name in ("tools.tar", "npm.tar", "build.tar", "tiro-ssh") and not args.audit:
        parser.error("Package transfer requires --audit")
    if name in ("tools.tar", "npm.tar", "build.tar"):
        from tools import bundle
        data = bundle(args.audit, group=name.removesuffix(".tar"))
    elif name == "tiro-ssh":
        data = ssh_client(args.audit)
    else:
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
            print(f"(set -eC; test ! -L {name}; curl --noproxy '*' -fsS --max-time 60 "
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
