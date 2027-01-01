"""Compose the callback-free and bounded scope-decoding experiments."""
from hashlib import sha256
from pathlib import Path
import runpy

import boundary
from boundary import check, digest, preview

PARENT = Path(__file__).resolve().parents[1]
JOIN = "c31fd36ce9d9522b5c5ef462805ac25919f98756dfc4910750ca2da3cafc765a"
AFTER = "c96f17f10dad0caf4024caabbcec5e2e086bb3d0007c7bb341ff5f5e9b7e1152"


def combine(seed, services, scopes):
    check(seed.keys() == services.keys() == scopes.keys(), "Unexpected file set")
    first = {n for n in seed if seed[n] != services[n]}
    second = {n for n in seed if seed[n] != scopes[n]}
    check(len(first) == 15 and len(second) == 4 and first.isdisjoint(second), "Unexpected edit set")
    files = {**services, **{n: scopes[n] for n in second}}
    check(digest(files) == JOIN, "Unexpected combined source")
    return files


def verify(source, original):
    seed, _ = boundary.verify(source, original)
    libraries = runpy.run_path(str(PARENT / "platform-hooks/hooks.py"))["transform"](seed.copy())
    services = runpy.run_path(str(PARENT / "platform-hooks/foreground.py"))["transform"](libraries)
    scopes = runpy.run_path(str(PARENT / "scope-codecs/codecs_guard.py"))["transform"](seed.copy())
    combined = combine(seed, services, scopes)
    clean, manifest = preview.inventory(source, combined, restricted=True)
    check(len(clean) == 339 and sha256(manifest).hexdigest() == AFTER, "Unexpected restricted preview")
    return clean, manifest


def materialize(source, original, dest):
    return boundary.write(dest, *verify(source, original))
