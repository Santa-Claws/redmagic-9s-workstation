"""Offline ELF dependency preflight. Reads local archives without running their code."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

TRIAL = "e747dc790ff7cc43a3e6173d3d6fb6acc4557f1630a56eee8eace3fee66527a0"
MANIFEST = "b3604fbe6cdcf50be8201d7ef2e988ee1f454d611e7c5eaad71a98801499b7de"
COMPAT = "d58a89b8184d7d0af44c6446a4b74c2fd6ee2ada15e45c032ab3362618e1f0cd"
TURNIP = "99fec79c279c40e677f54161e230a20f6cd783b9e4b579a2c71636503f2d6025"


def checked(path, expected):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
            raise ValueError(f"Digest mismatch for {path.name}")
    return path


def scan(path, files):
    with tarfile.open(path, "r|*") as archive:
        for member in archive:
            name = member.name.removeprefix("./")
            if not (re.fullmatch(r"usr/lib/[^/]+[.]so(?:[.][^/]+)?", name)
                    or name == "usr/bin/vulkaninfo"):
                continue
            key = Path(name).name
            if member.issym() or member.islnk():
                files[key] = Path(member.linkname).name
            elif member.isfile():
                files[key] = archive.extractfile(member).read()


def report(files):
    seen = set()
    todo = ["vulkaninfo", "libvulkan_freedreno.so"]
    missing = set()
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        data = files.get(name)
        if data is None:
            missing.add(name)
        elif isinstance(data, str):
            todo.append(data)
        else:
            if data[:6] != b"\x7fELF\x02\x01" or data[18:20] != b"\xb7\x00":
                raise ValueError("Expected AArch64 ELF for " + name)
            with tempfile.NamedTemporaryFile() as f:
                f.write(data)
                f.flush()
                dynamic = subprocess.check_output(["readelf", "-dW", f.name],
                                                  text=True, env={"LC_ALL": "C", "PATH": "/usr/bin"})
            todo.extend(re.findall(r"\(NEEDED\).*?\[(.*?)\]", dynamic))
    print("Referenced names:", len(seen), "Missing:", sorted(missing))
    print("KGSL device string in Turnip:", b"/dev/kgsl-3d0" in files["libvulkan_freedreno.so"])
    return not missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("trial", "manifest", "packages"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--turnip", type=Path)
    parser.add_argument("--compat", type=Path)
    args = parser.parse_args()
    files = {}
    scan(checked(args.trial, TRIAL), files)
    for row in checked(args.manifest, MANIFEST).read_text().splitlines():
        sha, filename = row.split()
        pkg = checked(args.packages / filename, sha)
        if not filename.endswith(".sig"):
            scan(pkg, files)
    print("Arch Linux ARM")
    ok = report(files)
    if args.turnip:
        print("Trierarch 0.6.1 Turnip static comparison only")
        scan(checked(args.turnip, TURNIP), files)
        if args.compat:
            payload = subprocess.check_output(["ar", "p", checked(args.compat, COMPAT), "data.tar.zst"])
            lib = subprocess.check_output(["bsdtar", "-xOf", "-",
                "./usr/lib/aarch64-linux-gnu/libdisplay-info.so.0.3.0"], input=payload)
            files["libdisplay-info.so.3"] = lib
            print("Including private libdisplay-info.so.3")
        ok = report(files) and ok
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
