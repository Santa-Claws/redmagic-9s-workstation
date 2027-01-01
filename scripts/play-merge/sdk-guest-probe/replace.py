"""Exercise one synthetic package in a dedicated, offline SDK guest only."""
from pathlib import Path
import re
import subprocess
import sys
import time

BASE = "org.redmagicworkstation.providertrial"
PKG = BASE + ".swap"


def check(ok, why):
    if not ok:
        raise RuntimeError(why)


def run(*args):
    return subprocess.check_output([guest, *args], text=True, timeout=100).strip()


def packages():
    return run("shell", "pm", "list", "packages", "--user", "0", "-U", "--show-versioncode", PKG)


def events():
    lines = run("logcat", "-d", "-s", "TiroProvider:I", "ActivityManager:W", "AndroidRuntime:E")
    return [line for line in lines.splitlines() if "TiroProvider: R " in line or PKG in line]


def await_events(before, expected, seconds=8):
    end = time.monotonic() + seconds
    while True:
        log = events()
        check(log[:len(before)] == before, "Log rotated, cannot attribute results")
        delta = "\n".join(log[len(before):])
        check("CHECK_FAILED" not in delta and "UNEXPECTED_" not in delta, "Inspector failed")
        if all(marker in delta for marker in expected):
            return delta
        check(time.monotonic() < end, "Missing event " + str(expected))
        time.sleep(.25)


def trial(launch_bad):
    uid = None
    for v in (1, 2, 3):
        apk = f"/files/provider-swap{v}.apk"
        result = run("install", *(["-r"] if uid else []), "--user", "0", apk)
        check(result.endswith("Success"), "Install failed")
        entry = re.fullmatch(r"package:" + re.escape(PKG) + rf" versionCode:{v} uid:(\d+)", packages())
        check(entry and (uid is None or uid == entry[1]), "Package, version or UID drift")
        uid = entry[1]
        before = events()
        component = PKG + "/" + BASE + ".Probe"
        run("shell", "am", "start", "--user", "0", "-n", component + r"\$Inspect")
        label = "PM_SINGLE" if v == 2 else "PM_LOCAL"
        delta = await_events(before, ["TiroProvider: R " + label])
        check("PROVIDER_CREATED" not in delta, "Unexpected startup")
        print(v, label, flush=True)
        if v == 2 and not launch_bad:
            continue
        before = events()
        run("shell", "am", "start", "--user", "0", "-n", component)
        if v == 2:
            delta = await_events(before, ["SecurityException", "FLAG_SINGLE_USER",
                                          "android.permission.INTERACT_ACROSS_USERS"])
            check("PROVIDER_CREATED" not in delta, "Unexpected provider")
            print("Startup denied", flush=True)
        else:
            ready = ["R PROVIDER_CREATED", "R RESUMED_LOCAL"]
            if v == 3 and launch_bad:
                # A cancelled restart is a measured failure. Never count it as recovery.
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline:
                    log = events()
                    check(log[:len(before)] == before, "Log rotated")
                    delta = "\n".join(log[len(before):])
                    check("refused to die" not in delta, "Android cancelled restart after denial")
                    if ready[-1] in delta:
                        break
                    time.sleep(.4)
            delta = await_events(before, ready)
            check(delta.index(ready[0]) < delta.index(ready[1]), "Startup order changed")
            print("Local provider resumed", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("inspect", "deny"):
        sys.exit("replace.py ISOLATED_GUEST_WRAPPER inspect|deny")
    guest = Path(sys.argv[1]).resolve(strict=True)
    check(run("shell", "getprop", "ro.kernel.qemu") == "1"
          and run("shell", "getprop", "ro.build.version.sdk") == "36"
          and run("shell", "getenforce") == "Enforcing"
          and run("shell", "am", "get-current-user") == "0", "Wrong guest")
    check(not packages(), "Need a clean guest")
    trial(sys.argv[2] == "deny")
    check(run("uninstall", PKG) == "Success" and not packages(), "Check guest cleanup")
