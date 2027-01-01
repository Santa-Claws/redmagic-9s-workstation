#!/usr/bin/env python3
"""Build an inert, unsigned source overlay. Never applies it to an Android checkout."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import json
import os
import re
import stat
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import modules
import reviewed
from trim import check, digest, read_tree
from wiring_settings import ROOT, CONTROLLER

NUBIA = HERE.parents[1] / "modules/nubia-settings"
PARTS = "device/nubia/sm8650-common/parts"
GATEWAY = "src/com/android/settings/core/gateway/SettingsGateway.java"
SETTINGS = [
    GATEWAY, "src/com/android/settings/datausage/AppDataUsage.java",
    "res/xml/app_data_usage.xml", "res/xml/top_level_settings.xml",
    "res/xml/top_level_settings_expressive.xml", "res/drawable/ic_homepage_system_dashboard.xml",
    "res/drawable/ic_settings_system_dashboard_expressive.xml",
]
CONTACTS = {"ContactScope", "ContactScopes", "ContactScopesApi", "ContactScopesStorage",
            "ContentProviderRedirector"}
EXPECTED = "c6b35643955bee97144701af9eed992e5e5a66d100fc84d7f205d9ea54f75d8c"


PROTECTED = "e34aaee5555efd4fcbf835c76f8c743dba35aba4b58b79c3c582002074d4d2b6"


def protected_files(frozen, files):
    # These paths are intentionally absent from the overlay. Pin the lower layer too.
    pins = (HERE / "protected.sha256").read_bytes()
    check(sha256(pins).hexdigest() == PROTECTED, "Protected path list changed")
    for row in pins.decode("ascii").splitlines():
        pin, name = row.split("  ")
        path = frozen / name
        check(name not in files and path.resolve() == path and path.is_file()
              and sha256(path.read_bytes()).hexdigest() == pin, "Protected source " + name)


def safe_name(name):
    parts = name.split("/")
    check(all(p and not p.startswith(".") and "\\" not in p and p.isprintable()
              for p in parts), "Unsafe source path")


def tree_entries(tree):
    # Reject opaque directories, whiteouts and any additional directory in an overlay.
    # pathlib.rglob() can silently skip unreadable directories, so walk explicitly.
    dirs, files = set(), {}
    todo = [tree]
    while todo:
        directory = todo.pop()
        check(directory.is_dir() and not directory.is_symlink(), "Unsafe directory")
        for path in [directory, *directory.iterdir()]:
            check(not any(x.startswith(("trusted.overlay.", "user.overlay."))
                          for x in os.listxattr(path, follow_symlinks=False)), "Overlay metadata")
            if path == directory:
                continue
            name = path.relative_to(tree).as_posix()
            safe_name(name)
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                dirs.add(name)
                todo.append(path)
                continue
            check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                  and not info.st_mode & 0o7111 and info.st_size <= 32 * 1024 * 1024,
                  "Unexpected source entry " + name)
            files[name] = path.read_bytes()
    expected = {p.as_posix() for name in files for p in Path(name).parents if p != Path(".")}
    check(dirs == expected, "Unexpected directory")
    return files


def contact_sources(scopes):
    files = {}
    for row in (HERE / "scopes.sha256").read_text().splitlines():
        pin, name = row.split()
        if not name.endswith(".java") or name[:-5] not in CONTACTS:
            continue
        path = scopes / name
        check(not path.is_symlink() and path.is_file(), name)
        data = path.read_bytes()
        check(sha256(data).hexdigest() == pin, name)
        package, = re.findall(rb"^package ([a-z.]+);$", data, re.M)
        folder = package.decode("ascii").replace(".", "/")
        files[f"frameworks/base/core/java/{folder}/{name}"] = data
    check(len(files) == len(CONTACTS), "Missing contact dependencies")
    return files


def nubia_settings(frozen, review, scratch):
    # Reuse the same feature generator as the on-device Settings update.
    # Only the gateway is allowed to be changed by both transforms.
    inputs = {}
    for name in SETTINGS:
        stock = (frozen / ROOT / name).read_bytes()
        inputs[name] = review.get(ROOT + name, stock)
        check(name == GATEWAY or inputs[name] == stock, name)
    with TemporaryDirectory(dir=scratch) as tmp:
        source, dest = Path(tmp) / "before", Path(tmp) / "after"
        reviewed.write_new(inputs, source)
        run([sys.executable, "-IB", NUBIA / "stage.py", source, frozen / PARTS, dest], check=True)
        changes = {ROOT + n: data for n, data in read_tree(dest).items() if inputs.get(n) != data}
    check(changes[ROOT + GATEWAY].count(b"NubiaDashboardFragment.class.getName()") == 1,
          "Missing Nubia gateway")
    check(ROOT + "res/xml/tiro_nubia.xml" in changes, "Nubia controls missing")
    check(ROOT + "res/xml/app_data_usage.xml" in changes, "Network summary missing")
    return changes


def merge(files, changes, allowed=()):
    for name, data in changes.items():
        check(name not in files or name in allowed, "Unexpected duplicate " + name)
        files[name] = data


def inventory(frozen, files, *, restricted=False, standalone=False):
    result = {}
    entries = []
    for name, data in sorted(files.items()):
        safe_name(name)
        path = frozen / name
        check(path.resolve() == path and path.is_relative_to(frozen), "Unsafe target " + name)
        check(not path.exists() or path.is_file(), name)
        original = path.read_bytes() if path.exists() else None
        if data == original:
            continue
        check("\n" not in name and not name.endswith((".pem", ".pk8", ".apk", ".key", ".jks")), name)
        entries.append([name, sha256(original).hexdigest() if original is not None else None,
                        sha256(data).hexdigest()])
        result[name] = data
    protected_files(frozen, result)
    modules.validate({p: d for p, d in result.items() if p.startswith((modules.APP, modules.SEARCH))},
                     restricted=restricted, standalone=standalone)
    manifest = {"format": 1, "profile": "disabled", "overlay_sha256": digest(result),
                "entries": entries}
    payload = (json.dumps(manifest, indent=2, ensure_ascii=True) + "\n").encode("ascii")
    return result, payload


def generate(frozen, review, donor, scopes, scratch):
    files = reviewed.generate(frozen, review, scratch)
    apps = modules.generate(frozen, review, donor, scratch)
    bp = {modules.SEARCH + folder + "/Android.bp" for folder in modules.PINS}
    check(set(files) & set(apps) == bp, "Unexpected AppSearch inputs")
    merge(files, apps, bp)
    merge(files, contact_sources(scopes))
    merge(files, nubia_settings(frozen, files, scratch), {ROOT + GATEWAY})
    check(b"GmsCompatLib.isTrusted(mContext)" in files[CONTROLLER], "Ungated Settings link")
    result, manifest = inventory(frozen, files)
    actual = sha256(manifest).hexdigest()
    check(actual == EXPECTED, f"Unreviewed preview {actual} ({len(result)} files)")
    return result, manifest


def verify(frozen, root):
    check(not root.is_symlink() and root.is_dir() and not root.stat().st_mode & 0o077,
          "Preview directory must be private")
    check({p.name for p in root.iterdir()} == {"tree", "inventory.json"}, "Unexpected preview entry")
    manifest = root / "inventory.json"
    check(not manifest.is_symlink() and manifest.is_file(), "Missing manifest")
    check(sha256(manifest.read_bytes()).hexdigest() == EXPECTED, "Unexpected inventory")
    tree = root / "tree"
    check(not tree.is_symlink() and tree.is_dir(), "Missing source overlay")
    files = tree_entries(tree)
    result, data = inventory(frozen, files)
    check(files == result and sha256(data).hexdigest() == EXPECTED, "Source or overlay changed")
    print(f"Verified {len(result)} source files with disabled Play modules", digest(result))


def main():
    os.umask(0o077)
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--inputs", nargs=3, type=Path, metavar=("REVIEW", "DONOR", "SCOPES"))
    args = parser.parse_args()
    frozen = args.frozen.resolve(strict=True)
    check(not args.dest.is_symlink(), "Destination must be a real directory")
    dest = args.dest.resolve()
    if args.inputs is not None:
        inputs = [p.resolve(strict=True) for p in args.inputs]
        check(not dest.exists() and dest.parent.is_dir() and all(not dest.is_relative_to(p)
              for p in [frozen, *inputs, HERE.parents[1]]), "Use a new output outside input trees")
        with TemporaryDirectory(dir=dest.parent, prefix=".preview-") as tmp:
            root = Path(tmp)
            files, data = generate(frozen, *inputs, root)
            dest.mkdir(mode=0o700)
            reviewed.write_new(files, dest / "tree")
            with (dest / "inventory.json").open("xb") as f:
                f.write(data)
    verify(frozen, dest)


if __name__ == "__main__":
    main()
