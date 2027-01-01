"""Offline replay against six exact classes in the disabled joint framework."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sdk-foundation"))
import dictionary as v

CLASSES = {
    "GmsCompatConfig$1": "6a530fda065b594745a8fdabc3f8133257ac63aaf1bf83881a272ac0d3373a81",
    "GmsCompatConfig$ArrayMapEntryReader": "438e6e9f608fb7af3c2d6ac7363c92f281ff0d60fb19d4eee0127804a1262d7e",
    "GmsCompatConfig$ArrayMapEntryWriter": "2e2bf170b3e3b66e4ffdbd9f24b4f38bb81c8fd6fc7d2b1ddfb0550f59f1a807",
    "GmsCompatConfig": "1236fc968dcbd1a9c47d0b69d4c4c35ef88307c7be33c5075e548a234a3908d5",
    "flags/GmsFlag": "00b66b371bac6927a9f7feecc5f3689775316e5d6896fe7af3509c535809ef67",
    "flags/GmsFlag$1": "0ddbc960ca2d459e5d311ecd70937139f7848bae64c98dd13e6f85d841dc6746",
}


def replay(frozen, joint, caps, tmp):
    src = joint / "tree/frameworks/base/core/java"
    pkg = "com/android/internal/gmscompat"
    v.require(src / pkg / "GmsCompatConfig.java", "47fe64d36cb60943074cf4bf651e40e5e808330c91ab296e023f8708479bca04")
    v.require(src / pkg / "flags/GmsFlag.java", "5ee53a39a40d55b2d5d77b7d6f691f2b43631e41349f43f975b9b07c4750caa0")
    raw = v.require(src / "android/app/compat/gms/GmsCompat.java",
                    "deb6a9b13b86d2a845ce15344477503495eb139cba75b4bd9b0082e06a8c5e79").read_text()
    start = raw.index("    public static boolean hasPermission(@NonNull String perm) {")
    method = raw[start:raw.index("\n    }", start) + 6]
    for name, digest in CLASSES.items():
        rel = Path(pkg) / (name + ".class")
        dest = tmp / "real" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(v.require(joint / "classes" / rel, digest).read_bytes())
    (tmp / "Caps.java").write_text("package com.android.internal.gmscompat;\n" + caps)
    (tmp / "GmsCompat.java").write_text(v.replace((HERE / "GmsCompat.java.in").read_text(),
                                                  "    // INSERT_HAS_PERMISSION", method))
    fixture = (HERE / "Exercise.java.in").read_text()
    for old, new in [("// INSERT_COMPARE", v.comparison()), ("TOKEN179", hex(v.TOKEN) + "L"),
                     ("TOKEN170", hex(v.EXPECTED) + "L")]:
        fixture = v.replace(fixture, old, new)
    (tmp / "Exercise.java").write_text(fixture)
    sdk = v.require(frozen / "prebuilts/sdk/36/public/android.jar",
                    "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    j = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    opts = dict(cwd=tmp, check=True, timeout=60, env=dict(PATH="/usr/bin:/bin", HOME=str(tmp),
                TMPDIR=str(tmp), LC_ALL="C.UTF-8", JAVA_TOOL_OPTIONS="-Xmx384m -XX:ActiveProcessorCount=2"))
    javac = [j / "javac", "--release", "17", "-proc:none", "-sourcepath", ""]
    subprocess.run(javac + ["-cp", f"real:{sdk}", "-d", "compiled", "Caps.java", HERE / "Projection.java",
                            "Exercise.java", "GmsCompat.java"], **opts)
    parser = HERE.parent / "parser"
    shim = (parser / "ArraySet.java").read_text()
    (tmp / "ArraySet.java").write_text(v.replace(shim, "    public ArraySet(E[]",
                                                "    public ArraySet() {}\n    public ArraySet(E[]"))
    subprocess.run(javac + ["-d", "shims", "ArraySet.java", parser / "ArrayMap.java",
                            parser / "SparseArray.java"], **opts)
    subprocess.run([j / "java", "-cp", f"shims:compiled:real:{sdk}",
                    "com.android.internal.gmscompat.Exercise"], **opts)


if __name__ == "__main__":
    if len(sys.argv) != 8:
        sys.exit("test.py FROZEN STOCK_OUT JOINT_CLASSES_ROOT HOST CATALOG CACHE SCRATCH")
    os.umask(0o077)
    *inputs, scratch = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    v.check(scratch.is_dir() and scratch.stat().st_uid == os.getuid()
            and not scratch.stat().st_mode & 0o077
            and not any(scratch.is_relative_to(p) for p in inputs), "need separate private scratch")
    frozen, stock, joint, host, catalog, cache = inputs
    with tempfile.TemporaryDirectory(dir=scratch) as name:
        root = Path(name)
        caps = v.build(frozen, stock, host, catalog, cache, root)
        with tempfile.TemporaryDirectory(dir=root) as trial:
            replay(frozen, joint, caps, Path(trial))
