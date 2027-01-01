"""Materialize an offline API 36 transport fixture from the reviewed projection."""
import runpy
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sdk-foundation"))
import dictionary as v

TEST = "com.android.internal.gmscompat.TransportTest"


def stage(joint, caps, out):
    proj = HERE.parent / "sdk-projection"
    pin = v.require
    dep = runpy.run_path(str(pin(proj / "test.py",
                            "18625edb792aff6a2778f2c86f16af71a174ddb4e4e64994914475d16aacd8a8")))
    pkg = Path("com/android/internal/gmscompat")
    src = joint / "tree/frameworks/base/core/java"
    pin(src / pkg / "GmsCompatConfig.java", "47fe64d36cb60943074cf4bf651e40e5e808330c91ab296e023f8708479bca04")
    pin(src / pkg / "flags/GmsFlag.java", "5ee53a39a40d55b2d5d77b7d6f691f2b43631e41349f43f975b9b07c4750caa0")
    raw = pin(src / "android/app/compat/gms/GmsCompat.java",
              "deb6a9b13b86d2a845ce15344477503495eb139cba75b4bd9b0082e06a8c5e79").read_text()
    start = raw.index("    public static boolean hasPermission(@NonNull String perm) {")
    guard = raw[start:raw.index("\n    }", start) + 6]
    classes = dep["CLASSES"] | {
        "StubDef": "69ad70c810b7f8a7671b366263ea1f47f3562f9480b00b87dd22ae7bd85c1972",
        "StubDef$1": "1f62ae15b689dee05354d2fedc6ff32953489c4c696902bdcc75f3ca5f24de7f",
    }
    for name, digest in classes.items():
        rel = pkg / (name + ".class")
        dest = out / "deps" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(pin(joint / "classes" / rel, digest).read_bytes())

    (out / "Caps.java").write_text("package com.android.internal.gmscompat;\n" + caps)
    (out / "GmsCompat.java").write_text(v.replace((HERE / "GmsCompat.java.in").read_text(),
                                                   "    // INSERT_HAS_PERMISSION", guard))
    (out / "Projection.java").write_bytes(pin(proj / "Projection.java",
            "6d9b1f8e93ea6b155039271c2d4eb3a5e86418eb32f66774835607de099cb5c0").read_bytes())
    exercise = pin(proj / "Exercise.java.in",
                   "bdee9a399675b98d3affb555699d68e0d55a891868cd35947493c0fb25974c2c").read_text()
    for old, new in [("// INSERT_COMPARE", v.comparison()), ("TOKEN179", hex(v.TOKEN) + "L"),
                     ("TOKEN170", hex(v.EXPECTED) + "L")]:
        exercise = v.replace(exercise, old, new)
    (out / "Exercise.java").write_text(exercise)
    (out / "TransportTest.java").write_bytes((HERE / "TransportTest.java.in").read_bytes())
