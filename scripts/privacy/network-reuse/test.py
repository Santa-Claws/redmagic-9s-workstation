"""Offline allocator and persistence tests against the pinned Android 16 sources."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "android-lab"))
import host

REPLAY = HERE.parent / "routing-lifecycle"
base = runpy.run_path(str(REPLAY / "test.py"))
PM = base["BASE"] + "services/core/java/com/android/server/pm/"
PINS = {
    **base["PINS"],
    PM + "AppIdSettingMap.java": "a8e9ef7e2fd5cf321b63646089fedaa875d16f657420d2b2fca0e3c4eadd835a",
    PM + "RemovePackageHelper.java": "45fe464c3b7652ec41340cfbdf10a1b7b2873c68ac4c88cf49e3f38d9da6c7bf",
    PM + "DeletePackageHelper.java": "547dd56b7519e55149c1d4a3615e09bc944716ec1c987edf01fa2344ee24e449",
    PM + "Settings.java": "b97932fee22221019c0d6d2c68382dda738032949a682f7bb1ae90de7a1c5bba",
    PM + "BroadcastHelper.java": "fae122a95ddfc354c0fa99397bdb7feaaae6f080a3a5fe282a6780ba48df76e6",
    base["SERVER"] + "BpfNetMaps.java": "c6c88800cf78a3288e81949a73ae439b434e2626c2fcbdcbca5e4426cde5e5f9",
}


def populate(tree, out):
    sources = {}
    for name, pin in PINS.items():
        data = (tree / name).read_bytes()
        host.require(sha256(data).hexdigest() == pin, "Re-audit changed input: " + name)
        sources[Path(name).stem] = data.decode().splitlines(keepends=True)

    def lines(name, first, last):
        return "".join(sources[name][first-1:last])

    package = "package org.example.reuse;"
    allocator = "".join(sources["AppIdSettingMap"])
    (out / "AppIdSettingMap.java").write_text(
        allocator.replace("package com.android.server.pm;", package))

    # Use the existing callback fixtures, without enabling the candidate release.
    policy, conn, pm = "NetworkPolicyManagerService", "ConnectivityService", "PermissionMonitor"
    excerpts = [
        lines("NetworkPolicyManager", 80, 113),
        lines(policy, 3419, 3421), lines(policy, 3424, 3436),
        lines(policy, 3439, 3450) + "}", lines(policy, 3489, 3494) + "}",
        lines(policy, 5661, 5687),
        lines(conn, 8443, 8443) + lines(conn, 8448, 8456)
        + lines(conn, 8465, 8467) + lines(conn, 8481, 8482),
        lines(pm, 280, 310), lines(pm, 833, 842), lines(pm, 1156, 1217),
    ]
    java = (REPLAY / "Replay.java.in").read_text()
    java = java.replace("/*EXCERPTS*/", "\n".join(excerpts))
    java = java.replace("/*INIT*/", lines(policy, 1231, 1231))
    java = java.replace("/*ADD*/", lines(pm, 940, 941))
    java = java.replace("/*REMOVE*/", lines(pm, 991, 991))
    java = java.replace("private void setUidPolicyUncheckedUL", "void setUidPolicyUncheckedUL")
    (out / "Replay.java").write_text(package + "\n" + java)

    test = (HERE / "NetworkReuseTest.java.in").read_text()
    snippets = {
        "DELETE": lines("RemovePackageHelper", 494, 512).replace("@CanBeALL @UserIdInt ", ""),
        "KEYS": "".join(lines(policy, n, n) for n in (406, 433, 435, 444)),
        "TRANSPORTS": lines(policy, 1266, 1290),
        # This host returns null tag names with binary XML. Select Android's text codec.
        "WRITE": lines(policy, 3198, 3217).replace(
            "Xml.resolveSerializer(outputStream);",
            "Xml.newFastSerializer(); out.setOutput(outputStream, \"UTF-8\");"),
        "SERIALIZE": lines(policy, 3225, 3244),
        "READ_UID": lines(policy, 7070, 7077),
        "RESTORE": lines(policy, 3049, 3061).replace("mUidPolicy.get(", "mUidPolicy.getOrDefault("),
        "LAN_REMOVE": lines(pm, 976, 980),
        "LAN_CLEAR": lines("BpfNetMaps", 368, 368),
    }
    for tag, snippet in snippets.items():
        token = "/*" + tag + "*/"
        host.require(test.count(token) == 1, "Missing insertion point: " + tag)
        test = test.replace(token, snippet.replace("UserHandle.", "android.os.UserHandle."))
    (out / "NetworkReuseTest.java").write_text(test)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("test.py FROZEN HOST_INPUT SCRATCH")
    os.umask(0o077)
    frozen, deps, scratch = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    host.require(not scratch.is_relative_to(frozen), "separate scratch")
    host.RUN = host.RUN.replace("-Xmx1650m", "-Xmx650m")
    host.run(frozen, deps, scratch, lambda out: populate(frozen, out),
             "org.example.reuse.NetworkReuseTest")
