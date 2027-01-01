# SPDX-License-Identifier: Apache-2.0
"""Replay generated Owner provider metadata on ARM64 using signed package data only."""
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
import stat
import sys
from tempfile import mkdtemp

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PM = ROOT / "services-boot-art/pm-guest"
DEX = "be8d96107ae944b5696a2944f375d9b495430cfee36a0ef725aa9ea7761f7558"


def load(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("review changed fixture " + path.name)
    return run_path(str(path))


scan = load(PM / "test.py", "c3170723f6cb9eff4d7c252b3165e872ad7caeb3f3daa25435e59ca6dc1d7439")
trial = load(HERE.parent / "test.py", "aa09ae348b5b8696d1efa281e489c896034de2ac18f7584d514a2b14f824332e")
require, pin, once = scan["require"], scan["pin"], trial["once"]


def sources(frozen, work):
    path = frozen / "frameworks/base/services/core/java/com/android/server/pm"
    origin = pin(path / "parsing/PackageInfoUtils.java",
                 "e8deb7e998297b25cbb16b8ddd3c92021187a9e72cd6e24be2a8f8e67ed91f52")
    update = load(ROOT / "services-identity/prepare.py",
                  "7639760bce486e7eeff6980e5d18b17f9f18c16c7d76fd1bffd9b471d860bc0c")
    old = pin(ROOT / "sdk-bound-state/OwnerSnapshot.java",
              "d2797ec749f23925e74ba04a645bc152d1c885ed7df7154bd1a9ca8e8411a4e2")
    identity = update["specialize"](old, work / "identity" / old.name, require)

    def write(name, text):
        target = work / (name + ".java")
        with target.open("x") as dst:
            dst.write(text)
        return target

    staged, router, local, packages = trial["sources"](write, identity, origin)
    enabled = write("OwnerRouter", once(router, "REVIEW = false;", "REVIEW = true;"))
    lookup = write("PackageInfoTrial", staged.replace("PackageInfoUtils", "PackageInfoTrial"))
    stock = write(*trial["resolution"](path, False))
    preview = write(*trial["resolution"](path, True))
    cluster = pin(PM / "Cluster.java", "b79f2d3463996867bb91c4d4a89e9b6bcdab160765a89a3be7d7afbc5b8efc8a")
    mark = '        System.out.println("PM PARCEL OK");'
    source = write("Cluster", once(cluster.read_text(), mark, mark + "\n        Projection.test(state);"))
    return source, (HERE / "Projection.java", local, packages, enabled, lookup, stock, preview)


def verify(lines):
    trace = [x for x in lines if x.startswith(("ROUTER ", "PM PARCEL", "ART-SMOKE child"))]
    require(trace == ["PM PARCEL OK", "ROUTER STOCK DENIED", "ROUTER OWNER ONLY",
                      "ROUTER PROCESS 42", "ROUTER PACKAGE 42", "ROUTER SNAPSHOTS OK",
                      "ART-SMOKE child-ok"], "unexpected generated metadata results")
    print(*trace[1:-1], sep="\n")


def run(frozen, out, catalog, work, prepare=sources, inspect=verify, digest=DEX):
    trial["flag_classes"](out / "soong/.intermediates", work / "classes")
    src, extra = prepare(frozen, work)
    cp = trial["server"]["service_path"](out, out / "soong/.intermediates")
    execute = scan["stage"](frozen, out, catalog, work, source=src, extra=extra,
                            dex=digest, dependencies=cp.split(os.pathsep))
    scan["boot"](execute, work)
    inspect((work / "console.log").read_text(errors="replace").splitlines())


def main(prepare=sources, inspect=verify, digest=DEX):
    if len(sys.argv) != 5:
        sys.exit("test.py FROZEN STOCK_OUT CATALOG PRIVATE_SCRATCH")
    os.umask(0o077)
    s = Path(sys.argv[-1]).lstat()
    require(os.getuid() and stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid()
            and stat.S_IMODE(s.st_mode) == 0o700, "use own private unprivileged scratch (0700)")
    frozen, out, catalog, scratch = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    for path in (frozen, out, catalog, ROOT.parents[1]):
        require(not scratch.is_relative_to(path), "separate scratch required")
    work = Path(mkdtemp(dir=scratch, prefix="router."))
    print("Private run", work.name, flush=True)
    try:
        run(frozen, out, catalog, work, prepare, inspect, digest)
    finally:
        for name in ("ramfs", "kernel"):
            (work / name).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
