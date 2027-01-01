# SPDX-License-Identifier: Apache-2.0
"""Generate a private diagnostic layer over exactly the disabled services-source tree."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

INPUT = "638aae0333a8d04dfdf6bfe2303ab5ee6be0e566ab85c78b973152fc6b0f6dc7"
OUTPUT = "98a70a3135f710275dfbdeb3fc7899c0c42aaaa14b527f64a036ee874d4772bb"
CORE = "frameworks/base/core/java/"
HOOKS = ("com/android/internal/gmscompat/", "android/app/compat/gms/")
# Only these individual compatibility log statements in shared framework files.
ADJACENT = {
    "android/app/Activity.java": {6067},
    "android/app/ActivityThread.java": {5736},
    "android/app/ActivityThreadHooks.java": {42},
    "android/app/ContextImpl.java": {2569, 2584},
    "android/app/Service.java": {886},
    "android/app/WallpaperManager.java": {801, 2026},
    "android/content/pm/PackageInstaller.java": {1137},
    "android/os/BinderDef.java": {59},
    "android/os/Debug.java": {2688, 2698},
    "android/os/HybridBinder.java": {34},
    "android/os/UpdateEngine.java": {275},
    "com/android/internal/app/ContentProviderRedirector.java": {134},
}
# All changed warnings/errors retain a fixed message at the original severity.
MESSAGES = {
    ("GmsCompatApp", 118): "Invalid duration",
    ("GmsHooks", 285): "Unknown Phenotype URI",
    ("GmsHooks", 345): "Unexpected projection",
    ("GmsHooks", 412): "Malformed exception parcel",
    ("GmsHooks", 441): "Reassigning Phenotype database",
    ("PlayStoreHooks", 322): "Manual broadcast failed",
    ("PlayStoreHooks", 357): "Storage allocation failed",
    ("StubDef", 247): "Exception stub failed",
    ("GmsFlag", 212): "Skipped append to non-string",
    ("GmsFlag", 238): "Flag type mismatch",
    ("GmcPackageManager", 90): "Session abandonment failed",
    ("SynchronousServiceBinding", 199): "Service bind failed",
    ("SynchronousServiceBinding", 204): "Service bind returned false",
    ("SynchronousServiceBinding", 216): "Service bind timed out",
    ("SynchronousServiceBinding", 223): "Interrupted while waiting for service",
    ("SynchronousServiceBinding", 307): "Service connection failed",
    ("Service", 886): "Foreground service request rejected",
    ("ActivityThreadHooks", 42): "Extra bind arguments unavailable",
    ("BinderDef", 59): "Binder creation failed",
    ("Debug", 2698): "Service dump failed",
}
# Matches reviewed standalone calls only. Refuse source drift before applying.
CALL = re.compile(r"^( +)(?:Log\.([deivw])\([^;]+?\)|e\.printStackTrace\(\));$", re.M)
LITERAL = re.compile(r' +Log\.[deivw]\((?:TAG|"\w+"), "[^"]*"\);')
METHOD = re.compile(r"^(    (?:public static void maybeLog\w+|private static void appendIntent)"
                    r"\([^{]+?\) \{)\n.*?^    \}", re.M | re.S)


def check(ok, error):
    if not ok:
        raise ValueError(error)


def digest(data):
    return sha256(data).hexdigest()


def read_tree(tree):
    check(tree.resolve(strict=True) == tree and tree.is_dir(), "canonical path required")
    manifest = tree.parent / "inventory.json"
    check(not manifest.is_symlink() and manifest.is_file(), "missing inventory")
    data = manifest.read_bytes()
    check(digest(data) == INPUT, "unreviewed overlay")
    inventory = json.loads(data)
    files = {}
    for item in tree.rglob("*"):
        check(not item.is_symlink(), "alias")
        if item.is_dir():
            continue
        name = str(item.relative_to(tree))
        check(name in inventory and item.is_file(), "unexpected source")
        files[name] = item.read_bytes()
        check(digest(files[name]) == inventory[name][1], "source drift")
    check(files.keys() == inventory.keys(), "incomplete tree")
    return inventory, files


def transform(tree):
    inventory, files = read_tree(tree)
    warnings = set()
    reviewed = set()
    for name in files:
        path = name.removeprefix(CORE)
        if not path.endswith(".java") or not (path.startswith(HOOKS) or path in ADJACENT):
            continue
        src = files[name].decode()
        stem = Path(name).stem
        if stem == "GmcDebug":
            # Avoid even constructing strings or inspecting extras under verbose tags.
            new, count = METHOD.subn(r"\1\n    }", src)
            check(count == 11 and "Log." not in new, "unexpected debug helpers")
        else:
            def redact(match):
                number = src.count("\n", 0, match.start()) + 1
                if path in ADJACENT:
                    if number not in ADJACENT[path]:
                        return match[0]
                    reviewed.add((path, number))
                if LITERAL.fullmatch(match[0]):
                    return match[0]
                level = match[2] or "w"
                if level in "ew":
                    key = (stem, number)
                    warnings.add(key)
                    return f'{match[1]}Log.{level}("GmsCompat", "{MESSAGES[key]}");'
                # Omit argument evaluation for diagnostic-only calls.
                return match[1] + "// Compatibility payload omitted."

            new = CALL.sub(redact, src)
        files[name] = new.encode()
        inventory[name][1] = digest(files[name])
    check(reviewed == {(k, n) for k, nums in ADJACENT.items() for n in nums}, "shared log drift")
    check(warnings == MESSAGES.keys(), "warning drift")
    data = (json.dumps(inventory, sort_keys=True, indent=2) + "\n").encode()
    check(digest(data) == OUTPUT, "output drift " + digest(data))
    return data, files


def stage(tree, output):
    check(output.resolve() == output and not output.is_relative_to(tree), "unsafe destination")
    data, files = transform(tree)
    output.mkdir(mode=0o700)
    for name, raw in files.items():
        path = output / "tree" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    (output / "inventory.json").write_bytes(data)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("stage.py SERVICES_SOURCE_TREE NEW_PRIVATE_DIRECTORY")
    stage(*map(Path, sys.argv[1:]))
