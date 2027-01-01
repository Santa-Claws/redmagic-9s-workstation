"""Try one fresh, explicitly checked app/SDK update after a failed LAN write."""
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
baseline = runpy.run_path(str(HERE.parent / "lan-membership/test.py"))
tools, method = baseline["tools"], baseline["method"]


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("review changed anchor " + old.splitlines()[0])
    return text.replace(old, new)


def outcomes(bpf):
    """Keep existing entry points for the rest of the monitor."""
    copies = []
    for op in ("add", "remove"):
        name = op + "Uid" + ("To" if op == "add" else "From") + "LocalNetBlockMap"
        body = method(bpf, "public void " + name + "(")
        body = once(body, "public void " + name, "boolean attempt" + op.title())
        catch = "        } catch (ErrnoException e) {"
        body = once(body, catch, "            return true;\n" + catch)
        copies.append(once(body, "\n    }", "\n        return false;\n    }"))
    name = "public boolean isUidBlockedFromUsingLocalNetwork"
    read = once(method(bpf, name + "("), name, "Boolean readBlocked")
    copies.append(once(read, "return false;", "return null;"))
    return "\n".join(copies)


def render(tree):
    source = tools["candidate"](tree)
    java, mark, _ = baseline["render"](tree, source, True).partition("    void capacity(")
    if not mark:
        raise ValueError("review membership replay")
    bpf = (tree / tools["SERVICE"] / "BpfNetMaps.java").read_text()
    java = once(java, "    static class BpfNetMaps {",
                "    static class BpfNetMaps {\n" + outcomes(bpf))
    active = method(java, "private void applyActiveLocalPermissions(")
    start = active.index("        final AttributionSource attributionSource =")
    stop = active.index("        if (permissionState == PermissionManager.PERMISSION_GRANTED)")
    retry = once((HERE / "Retry.java.in").read_text(), "/*PREFLIGHT*/", active[start:stop])
    # Only select installed ordinary app pairs. Other UIDs keep the existing path.
    enter = "        if (hasSdkSandbox(uid)) mLocalPairs.add(uid);"
    java = once(java, enter, """        if (hasSdkSandbox(uid)
                && refreshPair(uid, packageName, packageName, false)) return;
""" + enter)

    # Keep the candidate's unlocked UID vacancy queries and both token checks.
    java = once(java, "recheckLocalUid(uid, token),", "recheckLocalUid(uid, token, false),")
    java = once(java, "void recheckLocalUid(int uid, Object token)",
                "void recheckLocalUid(int uid, Object token, boolean retry)")
    java = once(java, """                retireLocalPair(uid);
            }""", """                writePair(uid, null, null, false, retry);
            } else {
                result = Result.UNCERTAIN;
            }""")
    # A removal may arrive before package manager membership is visible.
    removed = "private void localNetworkPackageRemoved(int uid) {"
    java = once(java, removed, removed + """
        Object token = mLocalPending.get(uid);
        if (token instanceof Ticket && ((Ticket) token).owner != null) mLocalPending.remove(uid);""")
    user = "mUsers.remove(user);"
    if user not in method(source, "public synchronized void onUserRemoved("):
        raise ValueError("review user removal")
    java = once(java, user, user + """
        mLocalPending.keySet().removeIf(uid -> user.equals(UserHandle.getUserHandleForUid(uid)));""")
    return java + retry + (HERE / "Cases.java.in").read_text()


def run(tree, scratch):
    baseline["run"](tree, scratch)  # Source and candidate pin checks, then both negative controls.
    with TemporaryDirectory(dir=scratch) as tmp:
        path = Path(tmp) / "Replay.java"
        path.write_text(render(tree))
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
