"""Execute the pinned stock and candidate UID paths using synthetic Android services."""
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
TOOLS = runpy.run_path(str(HERE / "candidate.py"))


def method(src, name, end="\n    }"):
    if src.count(name) != 1:
        raise ValueError("changed anchor " + name)
    start = src.index(name)
    return src[start:src.index(end, start) + len(end)]


def replay(tree, scratch):
    candidate = TOOLS["candidate"](tree)
    stock = (tree / TOOLS["MONITOR"]).read_text()
    compat = (tree/TOOLS["PM"].parent/"compat/PlatformCompat.java").read_text()
    template = (HERE/"Replay.java.in").read_text()
    for patched, source in enumerate((stock, candidate)):
        methods = [method(source, "private static boolean hasSdkSandbox("),
                   method(source, ("synchronized " if patched else "")+"void setLocalNetworkPermissions(")]
        if patched:
            owner = (HERE/"Owner.java.in").read_text()
            if owner not in source:
                raise ValueError("missing owner methods")
            methods.append(owner.replace('@GuardedBy("this")', '').replace('new ArrayMap<>', 'new HashMap<>'))
            methods.append(method(source, "private void applyActiveLocalPermissions("))
        remove = method(source, "public synchronized void onPackageRemoved(")
        # Extract only the local map section. Do not emulate netd traffic or VPN operations.
        local = remove.split("updateAppIdTrafficPermission(uid);", 1)[1].split(
            "// Get the appId permission", 1)[0].strip()
        if local != ("localNetworkPackageRemoved(uid);" if patched else TOOLS["REMOVED"].strip()):
            raise ValueError("unexpected local removal branch")
        user = method(source, "public synchronized void onUserRemoved(")
        cleanup = method(user, "if (mDeps.shouldEnforceLocalNetRestrictions(uid)) {", "\n                }")
        java = template.replace("/*METHODS*/", "\n".join(methods)).replace("/*REMOVE*/", local)
        if patched:
            java = java.replace("/*DEFER*/", method(user, "if (BpfNetMaps.isAtLeast25Q2()) {", "\n        }"))
            java = java.replace("/*RESET*/", "mLocalPairs.clear(); mLocalPending.clear();")
            java = java.replace("/*CASES*/", (HERE/"Deferred.java.in").read_text())
        java = java.replace("/*USER*/", cleanup).replace("/*COMPAT*/", method(
            compat, "public boolean isChangeEnabledByUidInternal("))
        java = java.replace("/*GATE*/", method(source, "public boolean shouldEnforceLocalNetRestrictions(",
                                               "\n        }")).replace("@Nullable ", "")
        with tempfile.TemporaryDirectory(dir=scratch) as work:
            path = Path(work)/"Replay.java"
            path.write_text(java)
            subprocess.run([shutil.which("java") or "java", "-Xmx96m", "-XX:ActiveProcessorCount=1",
                            "-XX:+UseSerialGC", "-XX:-UsePerfData", "-Djava.io.tmpdir="+work,
                            "-cp", work, str(path), str(patched)], cwd=work, env={}, check=True, timeout=30)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python3 -IB test.py FROZEN_ANDROID_ROOT PRIVATE_SCRATCH")
    tree, scratch = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    if scratch.is_relative_to(tree):
        sys.exit("use separate scratch")
    replay(tree, scratch)
