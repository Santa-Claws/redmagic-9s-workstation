# SPDX-License-Identifier: Apache-2.0
"""Compare the stock PM fallback with the actual Android 16 compatibility decision engine."""
from base64 import b64encode
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
import stat
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PM = HERE.parent / "pm-guest"
DEX = "5290dc6315316888fe1ea9fcc20f4bf91fa9fbdebd82c8b5efa13e7726644709"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(path, digest):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, f"review changed {path.name}")
    return data


def stage(pm, frozen, out, catalog, work):
    server = frozen / "frameworks/base/services/core/java/com/android/server"
    for path, digest in (
        ("compat/PlatformCompat", "233da326fc494e956fa45988ab10edef2b1479cdb6b8c0e06e143e3be1b52588"),
        ("compat/CompatConfig", "37bfa41e76944c1319e6f2a666cf818e9af61a94e3af2bb06946af5a3bb4b6cc"),
        ("compat/CompatChange", "0ae59430d33ce4b1e87948604380567882e12a23e828fef34a84963d98e2b95f"),
        ("pm/parsing/library/AndroidTestBaseUpdater",
         "9605574a6f12c33d788a284614da6755a27a540916ad7182fd94f177138007fb"),
        ("pm/parsing/library/PackageSharedLibraryUpdater",
         "9bdd4d904bc823ad0135a96cd5a4be981fb99cde561805eba2ed4f6a91e0b184"),
    ):
        pin(server / (path + ".java"), digest)
    xml = pin(out / "target/product/tiro/system/etc/compatconfig/services-platform-compat-config.xml",
              "42634042448e3d41d3fa4fbfeed4cb041848a6c2a53d19357f33fa7370d7120a")
    extra = work / "Eligibility.java"
    template = (HERE / "Eligibility.java.in").read_text()
    require(template.count("@SERVICES_XML@") == 1, "changed XML integration")
    extra.write_text(template.replace("@SERVICES_XML@", b64encode(xml).decode("ascii")))
    original = pin(PM / "Cluster.java", "b79f2d3463996867bb91c4d4a89e9b6bcdab160765a89a3be7d7afbc5b8efc8a")
    anchor = "        ScanPackageUtils.applyPolicy(parsed, 0, null, false);"
    require(original.decode().count(anchor) == 1, "changed scan integration")
    source = work / "Cluster.java"
    source.write_text(original.decode().replace(anchor, """
        com.android.server.compat.Eligibility.before(parsed);
""" + anchor + """
        com.android.server.compat.Eligibility.noTestLibraries(parsed);
        System.out.println("COMPAT POLICY OK");"""))
    return pm["stage"](frozen, out, catalog, work, source=source, extra=(extra,), dex=DEX,
                       dependencies=(frozen / "prebuilts/sdk/36/public/android.jar",))


def verify(lines):
    require([line for line in lines if line.startswith(("COMPAT ", "PM SIGNED", "PM POLICY"))] ==
            ["PM SIGNED", "COMPAT XML OK", "COMPAT BOUNDARY OK", "COMPAT LOCAL ENABLED",
             "COMPAT POLICY OK", "PM POLICY"], "eligibility trace mismatch")
    print("Stock local change 133396946 and fallback agree. No test library added.")


def run(frozen, out, catalog, work):
    script = PM / "test.py"
    pin(script, "c3170723f6cb9eff4d7c252b3165e872ad7caeb3f3daa25435e59ca6dc1d7439")
    pm = run_path(str(script))
    pm["boot"](stage(pm, frozen, out, catalog, work), work)
    verify((work / "console.log").read_text(errors="replace").splitlines())


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("test.py FROZEN STOCK_OUT CATALOG PRIVATE_SCRATCH")
    os.umask(0o077)
    s = Path(sys.argv[-1]).lstat()
    require(os.getuid() and stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid()
            and stat.S_IMODE(s.st_mode) == 0o700, "run unprivileged in own private scratch (0700)")
    frozen, out, catalog, scratch = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    for path in (frozen, out, catalog, HERE.parents[3]):
        require(not scratch.is_relative_to(path), "separate scratch required")
    work = Path(tempfile.mkdtemp(dir=scratch, prefix="compat."))
    print("Private run", work.name, flush=True)
    try:
        run(frozen, out, catalog, work)
    finally:
        for name in ("ramfs", "kernel"):
            (work / name).unlink(missing_ok=True)
