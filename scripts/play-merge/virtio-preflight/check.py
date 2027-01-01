"""Read-only Lineage 23.2 VirtIO inventory and incremental space estimate."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

TARGET = "android_device_virt_virtio_x86_64"
LOCK = "cd5776b28d7684f073ec0be964ab95b39fb4de59bae7eabda114af3529378564"
BASE = {
    "vendor/lineage/config/version.mk": "fb3aa162ce0912761de489ceaf6d74f365e779c422f69cdbbc43a9fe2bf6cb85",
    "vendor/lineage/config/common_full_tablet_wifionly.mk": "3682cbef9d6e38de264692bd3a92f3a58cbca3dcfce29a0c0782b79d67bf71a4",
    "build/release/release_configs/bp4a.textproto": "3f0a1de927826a70b2165ea6b2b378b87a78995d30645b44e741d82b5792871a",
    "build/make/target/product/core_64_bit_only.mk": "2b171621f7db73f719368ca34655f5a5a05cc39f4241021e3c091926a13a7ab5",
    "build/make/target/product/full_base.mk": "7e344dd59bc0e033740a7d45d93131e6c2804396b6c7c1f0141e74f51350c287",
}
PRODUCT = {
    "AndroidProducts.mk": "4580c6f096e7238057324fcfad0da85ce32670c6ef1cddb148ff4be3a80bcba8",
    "lineage_virtio_x86_64.mk": "81a990e3e39db661cfe2f3fcc0e5cd5dfd5512b8fe8fc14a0e680cbc41e3bdb6",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    with path.open("rb") as f:
        data = f.read(262145)
    require(len(data) <= 262144, "oversize metadata")
    return data


def inventory():
    data = read(Path(__file__).with_name("lock.json"))
    require(hashlib.sha256(data).hexdigest() == LOCK, "inventory drift")
    rows = json.loads(data)
    order = {}
    active = set()

    def walk(name):
        if name in order:
            return
        require(name not in active, "dependency cycle")
        active.add(name)
        for child in rows[name].get("dependencies", ()):
            walk(child)
        order[name] = rows[name]
        active.remove(name)

    walk(TARGET)
    require(len(order) == len(rows) == len({r["path"] for r in rows.values()}),
            "unreachable or duplicated path")
    return order


def urls(rows):
    for name, row in rows.items():
        api = f"https://api.github.com/repos/LineageOS/{name}/git/"
        sha = row["commit"]
        raw = f"https://raw.githubusercontent.com/LineageOS/{name}/{sha}/"
        yield name + ".ref", api + "ref/heads/lineage-23.2"
        yield name + ".commit", api + "commits/" + sha
        yield name + ".tree", api + "trees/" + sha
        if "dependencies" in row:
            yield name + ".deps", raw + "lineage.dependencies"
        if name == TARGET:
            for filename in PRODUCT:
                yield filename, raw + filename


def git_id(kind, body):
    return hashlib.sha1(kind + b" %d\0" % len(body) + body).hexdigest()


def verify(rows, folder):
    verified = 0
    for name, row in rows.items():
        ref, commit, tree = [json.loads(read(folder / (name + ext)))
                             for ext in (".ref", ".commit", ".tree")]
        sha = row["commit"]
        require(ref["ref"] == "refs/heads/lineage-23.2" and
                ref["object"]["type"] == "commit" and
                ref["object"]["sha"] == sha == commit["sha"] == tree["sha"],
                name + " ref drift")
        require(tree["truncated"] is False, "incomplete root listing")
        body = b"".join(e["mode"].lstrip("0").encode() + b" " + e["path"].encode()
                        + b"\0" + bytes.fromhex(e["sha"]) for e in tree["tree"])
        require(commit["tree"]["sha"] == row["tree"] == git_id(b"tree", body),
                name + " root tree drift")
        verified += int(commit["verification"]["verified"] is True)
        entries = {e["path"]: e for e in tree["tree"]}
        require(("lineage.dependencies" in entries) == ("dependencies" in row),
                name + " dependency manifest presence")
        files = dict(PRODUCT) if name == TARGET else {}
        if "dependencies" in row:
            files["lineage.dependencies"] = row["sha256"]
        for filename, digest in files.items():
            deps = filename == "lineage.dependencies"
            blob = read(folder / (name + ".deps" if deps else filename))
            require(entries[filename]["mode"] == "100644" and
                    entries[filename]["sha"] == git_id(b"blob", blob) and
                    hashlib.sha256(blob).hexdigest() == digest, filename + " drift")
            if deps:
                require(json.loads(blob) == [{"repository": child, "target_path": rows[child]["path"]}
                                             for child in row["dependencies"]],
                        name + " dependency mismatch")
    print(f"Matched {len(rows)} ref, commit and root tree records. "
          f"GitHub reports {verified} verified commits.")


def absent(root, relative):
    p = root
    for component in Path(relative).parts:
        p /= component
        try:
            p.lstat()
        except FileNotFoundError:
            return True
        require(not p.is_symlink() and p.is_dir(), relative + " path collision")
    return False


def capacity(available, output, dependencies, scratch, reserve):
    require(available >= 0 and output > 0, "invalid capacity or output size")
    rest = [dependencies, scratch, reserve]
    require(all(v is None or v >= 0 for v in rest), "negative estimate")
    total = output + sum(v for v in rest if v is not None)
    status = "SHORT" if available < total else ("UNKNOWN" if None in rest else "FITS_ESTIMATE")
    return status, total


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="mode", required=True)
    sub.add_parser("urls")
    sub.add_parser("verify").add_argument("metadata", type=Path)
    plan = sub.add_parser("plan")
    plan.add_argument("frozen", type=Path)
    plan.add_argument("workspace", type=Path, help="existing separate private directory")
    group = plan.add_mutually_exclusive_group(required=True)
    group.add_argument("--reference-out", type=Path)
    group.add_argument("--output-bytes", type=int)
    for k in ("dependency", "scratch", "reserve"):
        plan.add_argument("--" + k + "-bytes", type=int)
    args = ap.parse_args()
    rows = inventory()
    if args.mode == "urls":
        for name, url in urls(rows):
            print(name, url)
        return 0
    if args.mode == "verify":
        verify(rows, args.metadata)
        return 0
    root = args.frozen.resolve(strict=True)
    dest = args.workspace.resolve(strict=True)
    require(dest.is_dir() and dest.stat().st_uid == os.getuid() and
            dest.stat().st_mode & 0o077 == 0 and os.access(dest, os.W_OK | os.X_OK),
            "choose an existing private writable workspace")
    require(not dest.is_relative_to(root) and not root.is_relative_to(dest),
            "workspace overlaps frozen source")
    for file, expected in BASE.items():
        require(hashlib.sha256(read(root / file)).hexdigest() == expected, file + " drift")
    print("lineage_virtio_x86_64-bp4a-userdebug. Frozen inputs match. Dependency-first plan")
    for name, row in rows.items():
        require(absent(root, row["path"]), row["path"] + " exists, review overlap")
        print(row["path"], "LineageOS/" + name, row["commit"])
    print(f"{len(rows)} missing projects. Source staging required.")
    output = args.output_bytes
    if args.reference_out:
        ref = args.reference_out.resolve(strict=True)
        require(not dest.is_relative_to(ref) and not ref.is_relative_to(dest),
                "workspace overlaps reference")
        require(all((ref / part).is_dir() for part in ("soong", "host", "target/product/tiro")),
                "expected a complete tiro OUT_DIR")
        output = int(subprocess.check_output(
            ["/usr/bin/du", "-sx", "-B1", "--", ref], env={"LC_ALL": "C"}).split()[0])
    fs = os.statvfs(dest)
    require(not fs.f_flag & os.ST_RDONLY, "read-only workspace")
    available = fs.f_bavail * fs.f_frsize
    status, total = capacity(available, output, args.dependency_bytes, args.scratch_bytes,
                             args.reserve_bytes)
    print(f"Additional out estimate {output} B. Available {available} B. Free inodes {fs.f_favail}.")
    for name in ("dependency", "scratch", "reserve"):
        value = getattr(args, name + "_bytes")
        print(name, "unknown" if value is None else f"{value} B")
    print(f"{status} known budget {total} B, estimated shortfall {max(0, total-available)} B.")
    return 0 if status == "FITS_ESTIMATE" else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, TypeError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Preflight refused. {exc}")
