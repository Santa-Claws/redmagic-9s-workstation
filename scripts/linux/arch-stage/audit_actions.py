"""Inventory possible skipped maintenance from the frozen export, without executing it."""
import argparse
from fnmatch import fnmatchcase
from pathlib import Path
import re
import tarfile

from desktop_cache import reviewed

LOCAL = "var/lib/pacman/local/"
META = re.compile(r"(?:usr/share/libalpm/hooks/[^/]+\.hook|"
                  r"var/lib/pacman/local/[^/]+/(?:files|install|desc))")


def metadata(archive):
    data = {}
    with tarfile.open(archive, "r|xz") as tf:
        for entry in tf:
            path = entry.name.removeprefix("./").removeprefix("arch/")
            if path.startswith("etc/pacman.d/hooks/") and not entry.isdir():
                raise ValueError("Review local hook overrides first")
            if META.fullmatch(path):
                if path in data or not entry.isfile() or entry.size > 16_000_000:
                    raise ValueError("Unexpected package metadata")
                data[path] = tf.extractfile(entry).read().decode()
    return data


def candidates(hook, names, paths):
    # Deliberately overapproximate by including both install and upgrade,
    # retaining excluded targets and matching globs across directories.
    triggers = re.split(r"(?m)^\[Trigger\]\s*$", hook)[1:]
    if not triggers:
        raise ValueError("No triggers")
    matches = set()
    for block in triggers:
        fields = {}
        for line in block.split("[Action]", 1)[0].splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, value = (s.strip() for s in line.split("=", 1))
            fields.setdefault(key, []).append(value)
        kind, = fields["Type"]
        items = {"Path": paths, "Package": names}[kind]
        if set(fields["Operation"]) & {"Install", "Upgrade"}:
            positive = [p for p in fields["Target"] if not p.startswith("!")]
            if not positive:
                raise ValueError("No positive target")
            for pat in positive:
                matches.update(i for i in items if fnmatchcase(i, pat))
    return len(matches)


def report(data, planned):
    files, scripts = set(), []
    for name, version in sorted(planned.items()):
        base = f"{LOCAL}{name}-{version}/"
        desc = data[base + "desc"].splitlines()
        for key, value in (("%NAME%", name), ("%VERSION%", version)):
            if desc[desc.index(key) + 1] != value:
                raise ValueError("Export differs from plan")
        paths = data[base + "files"].split("\n\n", 1)[0].splitlines()
        if paths and paths[0] != "%FILES%":
            raise ValueError("Unexpected manifest")
        files.update(paths[1:])
        if base + "install" in data:
            scripts.append(name)
    hooks = {Path(k).name: candidates(v, planned, files)
             for k, v in sorted(data.items()) if k.endswith(".hook")}
    if not hooks:
        raise ValueError("Missing hooks")
    return scripts, hooks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    plan = {item[1]: item[2] for item in reviewed(args.plan.read_bytes())}
    scripts, hooks = report(metadata(args.archive), plan)
    print("Scriptlets", len(scripts), *scripts)
    print("Candidate hooks", sum(bool(n) for n in hooks.values()), "of", len(hooks))
    for name, count in hooks.items():
        if count:
            print(ascii(name), count)
