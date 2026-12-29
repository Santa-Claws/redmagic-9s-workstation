"""Plan against a disposable Arch ARM database. Never install or invoke hooks."""
import argparse
import concurrent.futures
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

MIRROR = "https://mirror.math.princeton.edu/pub/archlinuxarm/aarch64"
KEY = "68B3537F39A313B3E574D06777193F152BDBE6A6"
RING = "9403f923eed777ba0896a0b225e1522d3a7625234694c753ae26b27c29672aae"
REPOS = ("core", "extra", "alarm", "aur")


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def run(*args):
    return subprocess.check_output(args, text=True, env=dict(os.environ, LC_ALL="C"))


def plan(local, sync, db):
    shutil.copytree(local, db / "local")
    shutil.copytree(sync, db / "sync")
    config = db / "review.conf"
    config.write_text("[options]\nArchitecture = aarch64\nSigLevel = Required DatabaseOptional\n" +
                      "".join(f"[{r}]\nServer = {MIRROR}/{r}\n" for r in REPOS))
    pacman = ("pacman", "--config", config, "--dbpath", db)
    run(*pacman, "-Dk")
    omitted = []
    for desc in (db / "local").glob("*/desc"):
        name = desc.read_text().split("%NAME%\n")[1].splitlines()[0]
        if name == "linux-aarch64" or name == "linux-firmware" or name.startswith("linux-firmware-"):
            omitted.append(name)
            shutil.rmtree(desc.parent)
    run(*pacman, "-Dk")
    rows = run(*pacman, "-Sup", "--print-format", "%r %n %v %s %h %l").splitlines()
    print("Omitted in simulation only:", *sorted(omitted))
    return [parse(row) for row in rows]


def parse(row):
    repo, name, version, size, sha, url = row.split()
    filename = url.split("/")[-1]
    if (repo not in REPOS or url != f"{MIRROR}/{repo}/{filename}" or
            not re.fullmatch(r"[a-zA-Z0-9@_.+:-]+-(aarch64|any)\.pkg\.tar\.(xz|zst)", filename)
            or not filename.startswith(f"{name}-{version}-")
            or not re.fullmatch("[a-f0-9]{64}", sha) or not 0 < int(size) <= 128 << 20):
        raise ValueError("Unexpected repository metadata")
    return filename, name, version, int(size), sha, url


def fetch(url, dest, limit, offline):
    if dest.is_symlink():
        raise ValueError("Unexpected symlink")
    if not dest.exists() and not offline:
        with tempfile.NamedTemporaryFile(dir=dest.parent) as tmp:
            response = subprocess.run(["curl", "-q", "-fsS", "--proto", "=https", "--retry", "2",
                            "--max-time", "90", "--max-filesize", str(limit), "-o", tmp.name,
                            "--write-out", "%{http_code}", url], check=True,
                           stdout=subprocess.PIPE)
            if response.stdout != b"200":
                fail(url)
            os.link(tmp.name, dest)
    if not dest.is_file() or not 0 < dest.stat().st_size <= limit:
        raise ValueError(dest.name)


def fail(name):
    raise ValueError(name)


def verify(item, cache, ring, offline):
    filename, name, version, size, sha, url = item
    pkg = cache / filename
    sig = cache / (filename + ".sig")
    fetch(url, pkg, size, offline)
    if pkg.stat().st_size != size or digest(pkg) != sha:
        fail(filename)
    fetch(url + ".sig", sig, 16384, offline)
    result = subprocess.run(["gpgv", "--status-fd", "1", "--keyring", ring, sig, pkg],
                            text=True, capture_output=True, check=True)
    if not any(line.startswith("[GNUPG:] VALIDSIG " + KEY + " ") for line in result.stdout.splitlines()):
        fail("Unexpected signer for " + filename)
    info = run("bsdtar", "-xOf", pkg, ".PKGINFO").splitlines()
    for field, expected in [("pkgname", name), ("pkgver", version),
                            ("arch", filename.split(".pkg.tar.")[0].split("-")[-1])]:
        if [s for s in info if s.startswith(field + " = ")] != [f"{field} = {expected}"]:
            fail("Signed metadata mismatch for " + filename)
    return f"{sha}  {filename}\n{digest(sig)}  {sig.name}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("local", type=Path)
    parser.add_argument("ring", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--fetch", action="store_true", help="fetch missing packages and signatures")
    args = parser.parse_args()
    os.umask(0o077)
    ring = args.ring.resolve()
    if os.getuid() == 0 or digest(ring) != RING:
        fail("Run unprivileged with the reviewed Arch ARM keyring")
    cache = args.work / "packages"
    cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        items = plan(args.local, args.work / "sync", Path(d))
    size = sum(i[3] for i in items)
    if not items or size > 256 << 20 or len(set(i[0] for i in items)) != len(items):
        fail("Review plan before staging")
    print(f"{len(items)} packages, {size} bytes", flush=True)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda i: verify(i, cache, ring, not args.fetch), items))
    manifest = "".join(results)
    with tempfile.NamedTemporaryFile(dir=args.work, mode="w", delete=False) as tmp:
        tmp.write(manifest)
    os.replace(tmp.name, args.work / "verified.sha256")
    print("Verified package and signature pairs:", len(results))


if __name__ == "__main__":
    main()
