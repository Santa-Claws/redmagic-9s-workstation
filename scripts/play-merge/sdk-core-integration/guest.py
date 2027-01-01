# SPDX-License-Identifier: Apache-2.0
"""Extend the ARM provider trial without changing its baseline or digest."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / "sdk-core-provider/guest"
DEX = "04bc0f3f77395af18c28347ea7565d9501aa1bb4a7a5c1f329e7a3c488e88c23"


def pinned(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Changed trial " + path.name)
    return path


def extend(frozen, work):
    src, extra = original(frozen, work)
    projection, local, packages, router, *rest = extra
    p = pinned(projection, "f2a19fcef17cff352a73bdacf6f2212da65855f2ffc8dbaf95779d2d760c3ca4")
    out = work / "Projection.java"
    mark = "        var stopped = state.snapshot();"
    out.write_text(once(p.read_text(), mark, mark + """
        com.android.server.pm.parsing.AdmissionTrial.run(current, previous, original, stopped);"""))
    router.write_text(once(router.read_text(), "private static boolean eligible(", "static boolean eligible("))
    source = (ROOT / "sdk-core-admission/OwnerAdmission.java").read_text()
    body = run_path(str(ROOT / "sdk-core-authority/authority.py"))["extend"](source)
    if sha256(body.encode()).hexdigest() != "552fd794f978a7600e0c4e8bba650e4a8faff442d117bf03a5895fa0958885eb":
        raise ValueError("Admission drift")
    guard = work / "OwnerAdmission.java"
    guard.write_text(once(body, "Computer pm,", "AdmissionTrial pm,"))
    return src, (out, local, packages, router, *rest, guard, HERE / "AdmissionTrial.java")


def verify(lines):
    baseline(lines)
    if [line for line in lines if line.startswith("ADMISSION ")] != ["ADMISSION ARM 8"]:
        raise ValueError("Incomplete admission trial")
    print("ADMISSION ARM 8")


if __name__ == "__main__":
    path = pinned(BASE / "test.py", "7002b3ac828e6353f2eb51096bfaca2a0b45eef8687385ae14b0f7fea2daf351")
    trial = run_path(str(path))
    original, baseline, once = (trial[k] for k in ("sources", "verify", "once"))
    trial["main"](extend, verify, DEX)
