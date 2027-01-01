# SPDX-License-Identifier: Apache-2.0
"""Host-only PM snapshot to application metadata comparison. No USB or Android writes."""
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SERVER = ROOT / "sdk-bound-server"


def pinned(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("changed input " + path.name)
    return path


early = run_path(str(pinned(HERE.parent / "test.py",
        "cbd904818580f3873ebf133cc3843bd3a502dc20b284684bdd410b8bffb28a89")))
server = run_path(str(pinned(SERVER / "test.py",
        "b6d135b93a1472c8b97ef3e83a8d0c3cc28f6bb155b428efb11722151b0e9ab0")))
check = early["check"]
PKG = "package com.android.server.ext;"


def translated(identity, root):
    result = []
    pkg = pinned(SERVER / "OwnerPackages.java",
            "a93aee2f4a90ef8cd1bac2088e7d7057a02b6107cd370af64c9eafa9248e9c27")
    for path, old in ((identity, "package android.app;"), (pkg, "package com.android.server.am;")):
        text = path.read_text()
        check(text.count(old) == 1, "wrong input package")
        dest = root / path.name
        with dest.open("x") as f:
            f.write(text.replace(old, PKG))
        result.append(dest)
    return result


def compile_trial(frozen, stock, root, env, template, identity):
    # Include the same 1011-generation package tests and offline Android model.
    template = early["augment"](frozen, stock, root, env, template, identity)
    pinned(SERVER / "ServerTest.java.in", "a77803426667e81942d1d9070c052fe31f3290e61681601c043967e540651690")
    template = server["compile_trial"](frozen, stock, root, env, template, identity)
    base = stock / "soong/.intermediates"
    out = root / "compiled"
    cp = str(out) + os.pathsep + server["service_path"](stock, base)
    system = base / "build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system"
    java = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    trial = root / "extra"
    trial.mkdir()
    host = trial / "Host.java"
    host.write_bytes((HERE / "Host.java.in").read_bytes())
    subprocess.run([java / "javac", "-proc:none", "--system", system, "-sourcepath", "", "-cp", cp,
            "-J-Xmx768m", "-XDstringConcat=inline", "-d", out, *translated(identity, trial),
            HERE / "OwnerReceipt.java", HERE / "OwnerObservation.java", host],
            cwd=root, env=env, check=True, timeout=90)
    check(template.rstrip().endswith("\n}"), "unexpected template")
    return template.rstrip()[:-1] + (HERE / "Compare.java.in").read_text() + "}\n"


if __name__ == "__main__":
    if len(sys.argv) != 7:
        sys.exit("test.py FROZEN STOCK_OUT OVERLAY_TREE CATALOG HOST_DEPS SCRATCH")
    os.umask(0o077)
    early["bound"]["trial"](*(Path(v).resolve(strict=True) for v in sys.argv[1:]),
                            server=compile_trial, companion=1011)
