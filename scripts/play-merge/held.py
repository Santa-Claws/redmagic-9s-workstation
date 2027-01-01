#!/usr/bin/env python3
"""Check the frozen QPR2 held-file audit and enumerate coupled review changes."""
import argparse
from hashlib import sha256
from pathlib import Path

BASE = "868b4944f804181130c837261d357e7858a69356e35c5924146327d03a73f345"
HELD = "f4682102c5cee3d4696ff163bf9387a44b4f3f07dd21ee6149522530d7e1e402"


def check(ok, reason):
    if not ok:
        raise SystemExit(f"Held review changed: {reason}")


def inventory(root):
    check(root.is_dir() and not root.is_symlink(), root)
    names = set()
    for path in root.rglob("*"):
        check(not path.is_symlink(), path)
        if not path.is_dir():
            check(path.is_file(), path)
            names.add(path.relative_to(root).as_posix())
    return names


def digest(root, names):
    result = sha256()
    for name in sorted(names):
        path = root / name
        check(not path.is_symlink(), name)
        blob = sha256(path.read_bytes()).digest() if path.exists() else b"-"
        result.update(name.encode() + b"\0" + blob)
    return result.hexdigest()


def audit(source, stage):
    held = stage / "held"
    review = stage / "review"
    names = inventory(held)
    rows = [line.partition("\t")[2] for line in (stage / "report.tsv").read_text().splitlines()
            if line.startswith("held\t")]
    check(len(rows) == 51 and sorted(rows) == sorted(names), "report or inventory")
    check(digest(held, names) == HELD, "held content")
    check(digest(source, names) == BASE, "original source")
    included = inventory(review)
    check(not names.intersection(included), "held path in review")
    check(not any(p.startswith(("art/", "system/sepolicy/", "tools/metalava/"))
                  for p in included), "additional sensitive project changes")

    # Track dependencies by source file, including native implementations outside ART.
    tokens = {"enableDynCodeLoadingChecks": 2, "/gmscompat_fd_": 7,
              "edit-gos-package-state": 1, "updatePermissionStateAndInvalidateCache": 4}
    hits = {word: [] for word in tokens}
    for name in sorted(included):
        data = (review / name).read_bytes()
        for word, files in hits.items():
            if word.encode() in data:
                files.append(name)
    for word, files in hits.items():
        print(word, *files, sep="\n  ")
        check(len(files) == tokens[word], word)
    print("51 held deltas match the audit and remain excluded. Runtime blockers remain.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("stage", type=Path)
    args = parser.parse_args()
    audit(args.source, args.stage)
