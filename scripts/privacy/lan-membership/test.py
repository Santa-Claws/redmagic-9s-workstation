"""Reproduce LAN membership changes across individual UID map operations offline."""
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "local-uid"
previous = runpy.run_path(str(BASE / "test.py"))
tools, method = previous["TOOLS"], previous["method"]
CONN = Path("packages/modules/Connectivity")
WRITER = CONN / "staticlibs/device/com/android/net/module/util/SingleWriterBpfMap.java"
NETD = CONN / "bpf/progs/netd.c"
COMPAT = tools["PM"].parent / "compat"
EXTRA = {
    WRITER.with_name("BpfMap.java"):
        "f7868c22dd89a5aacda69c5fdcbfaa10915ba3ff8b43d73430b7317a70155dc7",
    WRITER: "baceaa0f723448cc46a571bb25710bb3d5efc5a23015be90a2d7a60218791cdf",
    NETD: "c0ff8a22bb7cfbd1c083e744cf93560199f0e49e0ac619cd0745b7da815f0144",
    NETD.parent / "include/bpf_helpers.h":
        "d4acb53d157b416bf1267a1947682c12c2703916e2754b35d01c950337d65638",
    COMPAT / "CompatConfig.java": "37bfa41e76944c1319e6f2a666cf818e9af61a94e3af2bb06946af5a3bb4b6cc",
    COMPAT / "CompatChange.java": "0ae59430d33ce4b1e87948604380567882e12a23e828fef34a84963d98e2b95f",
}


def render(tree, source, patched):
    # Keep the prior synthetic services. Replace its map and case list.
    prefix, marker, _ = (BASE / "Replay.java.in").read_text().partition("    void noDelete(")
    if (not marker or prefix.count("    static class BpfNetMaps {") != 1
            or prefix.count("    record ApplicationInfo") != 1
            or prefix.count("final Set<String> optedIn = new HashSet<>();") != 1
            or prefix.count("optedIn.contains(name)") != 2):
        raise ValueError("review local-uid replay template")
    java = (prefix[:prefix.index("    static class BpfNetMaps {")]
            + (HERE / "Map.java.in").read_text()
            + prefix[prefix.index("    record ApplicationInfo"):]
            + (HERE / "Cases.java.in").read_text())
    java = java.replace("final Set<String> optedIn = new HashSet<>();",
                        (HERE / "Eligibility.java.in").read_text()).replace(
                            "optedIn.contains(name)", "eligibility.enabled(name)")
    change = (tree / COMPAT / "CompatChange.java").read_text()
    writer = (tree / WRITER).read_text()
    bpf = (tree / tools["SERVICE"] / "BpfNetMaps.java").read_text()
    capacity = re.search(r"local_net_blocked_uid_map, HASH, uint32_t, bool, (-?\d+),",
                         (tree / NETD).read_text())
    if not capacity or capacity[1] != "-1000":
        raise ValueError("review map capacity")
    limit = abs(int(capacity[1]))
    pieces = [method(source, "private static boolean hasSdkSandbox("),
              method(source, ("synchronized " if patched else "") + "void setLocalNetworkPermissions(")]
    owner = (BASE / "Owner.java.in").read_text()
    if patched:
        if owner not in source:
            raise ValueError("review membership candidate")
        pieces += [owner.replace('@GuardedBy("this")', '').replace("new ArrayMap<>", "new HashMap<>"),
                   method(source, "private void applyActiveLocalPermissions(")]
    user = method(source, "public synchronized void onUserRemoved(")
    remove = method(source, "public synchronized void onPackageRemoved(")
    local = remove.split("updateAppIdTrafficPermission(uid);", 1)[1].split(
        "// Get the appId permission", 1)[0].strip()
    if local != ("localNetworkPackageRemoved(uid);" if patched else tools["REMOVED"].strip()):
        raise ValueError("review removal path")
    chunks = {
        "LIMIT": str(limit),
        "OVERRIDES": "\n".join(method(change, name) for name in (
            "private void addPackageOverrideInternal(", "private void removePackageOverrideInternal(",
            "boolean isEnabled(ApplicationInfo", "private synchronized void notifyListener(")),
        "WRITER": "\n".join(method(writer, name) for name in (
            "public synchronized void updateEntry(", "public synchronized boolean deleteEntry(",
            "public synchronized V getValue(")).replace("@NonNull ", ""),
        "BPF": "\n".join(method(bpf, name) for name in (
            "public void addUidToLocalNetBlockMap(", "public boolean isUidBlockedFromUsingLocalNetwork(",
            "public void removeUidFromLocalNetBlockMap(")),
        "METHODS": "\n".join(pieces),
        "GATE": method(source, "public boolean shouldEnforceLocalNetRestrictions(", "\n        }"),
        "COMPAT": method((tree / COMPAT / "PlatformCompat.java").read_text(),
                         "public boolean isChangeEnabledByUidInternal("),
        "REMOVE": local,
        "DEFER": method(user, "if (BpfNetMaps.isAtLeast25Q2()) {", "\n        }") if patched else "",
        "USER": method(user, "if (mDeps.shouldEnforceLocalNetRestrictions(uid)) {", "\n                }"),
        "CANDIDATE": str(patched).lower(),
        "CALLS": """for (int key : PAIR) {
            run(r -> r.inactiveRace(key));
            for (Retirement event : Retirement.values()) run(r -> r.failedRetirement(key, event));
        }""" if patched else "",
        "RETIRE": (HERE / "Retire.java.in").read_text() if patched else "",
    }
    for key, body in chunks.items():
        tag = "/*" + key + "*/"
        if java.count(tag) != 1:
            raise ValueError("review token " + tag)
        java = java.replace(tag, body)
    return java.replace("@Nullable ", "")


def run(tree, scratch):
    candidate = tools["candidate"](tree)
    for file, digest in EXTRA.items():
        if sha256((tree / file).read_bytes()).hexdigest() != digest:
            raise ValueError("review changed " + file.name)
    for patched, source in [(False, (tree / tools["MONITOR"]).read_text()), (True, candidate)]:
        with TemporaryDirectory(dir=scratch) as tmp:
            path = Path(tmp) / "Replay.java"
            path.write_text(render(tree, source, patched))
            subprocess.run([shutil.which("java") or "java", "-Xmx96m", "-XX:+UseSerialGC",
                            "-XX:ActiveProcessorCount=2", "-XX:-UsePerfData", "-Djava.io.tmpdir=" + tmp,
                            "-cp", tmp, str(path)], cwd=tmp, env={}, timeout=30, check=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("test.py FROZEN PRIVATE_SCRATCH")
    os.umask(0o077)
    tree, scratch = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    if (not scratch.is_dir() or scratch.is_relative_to(tree)
            or scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077):
        sys.exit("use a separate private scratch directory (0700)")
    run(tree, scratch)
