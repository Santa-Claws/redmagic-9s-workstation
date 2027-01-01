#!/usr/bin/env python3
"""Derive or check a private, disabled source overlay without a build or mount."""
from argparse import ArgumentParser
from pathlib import Path
import os
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import boundary
import restricted
import standalone
from boundary import check, preview
sys.path.insert(0, str(HERE.parent / "graph"))
import run as graph


def validate_paths(source, original, destination, verify_only):
    check(os.getuid() == os.geteuid() != 0, "Use an ordinary account")
    for directory in (source, original, destination.parent):
        check(directory.is_dir() and directory.resolve(strict=True) == directory, "Use canonical inputs")
    graph.private(original)
    graph.private(destination.parent)
    paths = [source, original, destination, HERE.parents[2]]
    for i, p in enumerate(paths):
        for q in paths[:i]:
            check(not p.is_relative_to(q) and not q.is_relative_to(p), "Overlapping paths")
    check(destination.resolve(strict=False) == destination, "Unexpected destination")
    if verify_only:
        check(destination.is_dir(), "Missing output")
        graph.private(destination)
    else:
        check(not os.path.lexists(destination), "Output already exists")


def compare(directory, expected, manifest):
    check(directory.is_dir() and not directory.is_symlink(), "Unexpected output")
    check({x.name for x in directory.iterdir()} == {"tree", "inventory.json"}, "Unexpected entries")
    inv = directory / "inventory.json"
    check(inv.is_file() and not inv.is_symlink() and inv.read_bytes() == manifest, "Inventory changed")
    check(preview.tree_entries(directory / "tree") == expected, "Output tree changed")


def derive(source, original, destination, profile, verify_only):
    validate_paths(source, original, destination, verify_only)
    preview.verify(source, original)
    expected, manifest = profile.verify(source, original)
    if not verify_only:
        boundary.write(destination, expected, manifest)
    compare(destination, expected, manifest)
    print("Verified disabled overlay", len(expected), "files", profile.AFTER)


def main():
    parser = ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("source", "preview"):
        parser.add_argument(name, type=graph.path)
    parser.add_argument("destination", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--standalone", action="store_true", help="omit the client library and restore the default AIDL generator")
    group.add_argument("--restricted", action="store_true", help="also remove optional hooks and validate scope data")
    parser.add_argument("--verify-only", action="store_true", help="check an existing overlay without writing")
    args = parser.parse_args()
    os.umask(0o077)
    derive(args.source, args.preview, args.destination.absolute(),
           standalone if args.standalone else restricted if args.restricted else boundary, args.verify_only)


if __name__ == "__main__":
    main()
