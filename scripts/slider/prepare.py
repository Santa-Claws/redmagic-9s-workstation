#!/usr/bin/env python3
"""Stage the reviewed rootless profiles in a clean Trierarch terminal over USB."""
import argparse
import hashlib
import io
import secrets
import shlex
import socket
import subprocess
import tarfile

from control import AWAKE, FOCUS, ROOT, adb, check, running


def bundle():
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name in ("linux/trierarch-audio-profile.sh", "slider/install.sh",
                     "slider/session.sh", "slider/bridge.sh", "slider/health.sh"):
            path = ROOT / "scripts" / name
            data = path.read_bytes()
            info = tarfile.TarInfo(path.name)
            info.mode = 0o600
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return out.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--idle-terminal", action="store_true", required=True,
                        help="Confirm the empty internal prompt after PRoot setup")
    parser.parse_args()
    ready = AWAKE + " && " + FOCUS
    if not check(ready) or running():
        raise SystemExit("Expected unlocked, idle Trierarch. No transfer.")
    data = bundle()
    digest = hashlib.sha256(data).hexdigest()
    token = secrets.token_hex(12)
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        port = server.getsockname()[1]
        server.listen(1)
        server.settimeout(20)
        endpoint = f"tcp:{port}"
        command = (
            "(set -e; umask 077; test -s config/profiles/trierarch-arch-proot-hyprland.toml; "
            "test ! -e config/profiles/rm9s.toml; test ! -e config/profiles/slider.toml; "
            "mkdir rm9s-usb; "
            f"curl --noproxy '*' -fsS --max-time 10 http://127.0.0.1:{port}/{token} -o rm9s-usb/setup.tar; "
            f"echo '{digest}  rm9s-usb/setup.tar' | sha256sum -c -; "
            "tar -xf rm9s-usb/setup.tar -C rm9s-usb; "
            ". rm9s-usb/trierarch-audio-profile.sh; sh rm9s-usb/install.sh; echo PROFILES_READY)"
        )
        adb("reverse", "--no-rebind", endpoint, endpoint)
        try:
            text = shlex.quote(command.replace(" ", "%s"))
            adb("shell", f"{ready} && input text {text} && {ready} && input keyevent ENTER")
            conn, _ = server.accept()
            with conn:
                conn.settimeout(4)
                with conn.makefile("rb") as stream:
                    line = stream.readline(512)
                    if not line.startswith(f"GET /{token} HTTP/1.".encode()):
                        raise SystemExit("Unexpected request")
                    for _ in range(32):
                        if stream.readline(1024) == b"\r\n":
                            break
                    else:
                        raise SystemExit("Invalid request")
                    conn.sendall(f"HTTP/1.1 200 OK\r\nContent-Length: {len(data)}\r\nConnection: close\r\n\r\n".encode() + data)
                    while stream.read(1):
                        raise SystemExit("Unexpected request body")
        finally:
            subprocess.run(["adb", "-d", "reverse", "--remove", endpoint], check=True, timeout=8)
    print("Transfer finished. Verify PROFILES_READY in Trierarch before launching.")


if __name__ == "__main__":
    main()
