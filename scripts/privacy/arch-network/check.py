"""Offline source assertions. Never execute a helper or contact a network."""
from pathlib import Path
from hashlib import sha256
import re
import sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
TERMINAL = "modules/arch-terminal/"
DESKTOP = "modules/desktop-host/"
LINUX = "scripts/linux/"
A = "{http://schemas.android.com/apk/res/android}"
BASE = "frameworks/base/"
OS = BASE + "core/java/android/os/"
SERVER = BASE + "services/core/java/com/android/server/"
CONNECT = "packages/modules/Connectivity/"
SERVICE = CONNECT + "service/src/com/android/server/"
PINS = {
    SERVER+"connectivity/Vpn.java": "4514d2e68cb0e3b02e72ee9ea64a6ffd2c66f245b1e4025f76b7f7448b6c1437",
    SERVER+"net/NetworkPolicyManagerService.java": "649ac27c3635c13fa3fbc7aceeb068d5e43711f740d73db68a1a2d515b51a19e",
    OS+"Process.java": "19f67766600b2f4f8fd787e8afd0afe28696d6ce9923c97e0a49e863cf5ba28e",
    OS+"UserHandle.java": "298a40e75588236934e592a643031f68f2f72c4381e60289e4724accfec180ba",
    BASE+"data/etc/platform.xml": "0903fa9670d90dd95185450e00c9275a110c4653bbf3c2c09ce33868812a21a2",
    SERVICE+"connectivity/PermissionMonitor.java": "a3b7cf85411cb2b525f34d900cf3ab0b8c1b5eadf190ca74b1aeae84e9fca59d",
    SERVICE+"ConnectivityService.java": "306c3feac721d618598324e54a4d55081594ac76ac82634a62e208814867855b",
    CONNECT+"bpf/progs/netd.c": "c0ff8a22bb7cfbd1c083e744cf93560199f0e49e0ac619cd0745b7da815f0144",
    "system/core/libcutils/include/private/android_filesystem_config.h":
        "2eb9796845c95fb02cb6928c1f30f19fe2b1df8e0a7668fe72aaf12517ac333d",
}


def require(test, message):
    if not test:
        raise ValueError(message)


def ordered(source, *texts):
    pos = 0
    for text in texts:
        start = source.find(text, pos)
        require(start >= 0, f"review missing or reordered source fragment {text}")
        pos = start + len(text)


def launcher(src):
    ordered(src, "const uid = 65532", "runtime.LockOSThread()", 'case "verify":',
            'case "trial", "gpu", "wayland", "wayland-gpu", "weston":',
            'panic("Unexpected mode")', "\n\tcheck(syscall.Unshare(syscall.CLONE_NEWNET))",
            "check(syscall.Chroot(base))", "noNewPrivileges, 1,",
            "check(syscall.Setgroups([]int{}))", "check(syscall.Setgid(uid))",
            "check(syscall.Setuid(uid))", "len(groups) == 0", "runWayland(gpu, weston)",
            "gpuTest()", 'exec.Command("/bin/bash"')
    require(src.count("case ") == 2, "review new launcher modes")
    require(not re.search(r'ExtraFiles|Setns|setns|Socket\(|Dial\(|Listen\(|"net(?:/[^"]*)?"', src),
            "review new network or descriptor handling")
    require(src.count("Setgroups(") == 1, "review group changes")


def mirror(src):
    ordered(src, 'String url="https://"+MIRROR+', "setInstanceFollowRedirects(false)",
            "checkMirror.setSaveEnabled(false)", "verify=!gpu && checkMirror.isChecked()",
            'pkg=verify?fetch("",1825508):null', 'sig=verify?fetch(".sig",566):null',
            'new ProcessBuilder("/product/bin/su"', "p=b.start()", "Verifier ready / UID 65532",
            "out.write(pkg)", "out.write(sig)", "checkMirror.setChecked(false)")
    require(src.count("fetch(") == 3 and src.count("openConnection(") == 1,
            "review additional terminal requests")


def project():
    def read(filename):
        return (ROOT/filename).read_text()

    for directory, name in ((TERMINAL, "archterminal"), (DESKTOP, "desktop")):
        manifest = ET.fromstring(read(directory+"AndroidManifest.xml"))
        require(manifest.get("package") == "org.redmagicworkstation."+name and
                manifest.get(A+"sharedUserId") is None, "review package identity")
        require([p.get(A+"name") for p in manifest.findall("uses-permission")] ==
                ["android.permission.INTERNET"], "review app permissions")
    launch = read(TERMINAL+"launcher.go")
    app = read(TERMINAL+"Terminal.java")
    launcher(launch)
    mirror(app)
    ordered(read(TERMINAL+"WaylandActivity.java"), "/libtiro.so", 'new ProcessBuilder("/product/bin/su"',
            '" weston"', '" wayland-gpu"', '" wayland"')
    ordered(read(TERMINAL+"verify-sample.sh"), "$(id -u) == 65532", "sha256sum -c -",
            "sha256sum -c -", "gpgv --status-fd", "VALIDSIG")
    for helper, uid in (("arch-base", "guestID"), ("arch-probe", "65534")):
        ordered(read(LINUX+helper+"/main.go"), "Chroot:", f"Uid: {uid}, Gid: {uid}",
                "Cloneflags: syscall.CLONE_NEWNET")
    ordered(read(LINUX+"arch-base/extract.go"), "const guestID = 65532")
    ordered(read(LINUX+"guest"), "socket.getaddrinfo(", "cmd = ['proot'", ":/etc/hosts", "subprocess.call(")
    ordered(read(DESKTOP+"Desktop.java"), "new ProcessBuilder(args)", "libtrierarch-cli.so",
            'verb,"slider"')
    for profile in ("scripts/slider/install.sh", LINUX+"arch-stage/trial-profile.sh"):
        ordered(read(profile), 'runtime = "proot"')
    # Ensure the guard rejects representative changes without editing any helper.
    for check, original, old, new in (
            (launcher, launch, "CLONE_NEWNET", "CLONE_NEWNS"),
            (launcher, launch, "Setgroups([]int{})", "Setgroups([]int{3003})"),
            (launcher, launch, "const uid = 65532", "const uid = 0"),
            (launcher, launch, "cmd.Env =", "cmd.ExtraFiles ="),
            (mirror, app, "setInstanceFollowRedirects(false)", "setInstanceFollowRedirects(true)"),
            (mirror, app, "pkg=verify?", "pkg=true?")):
        try:
            check(original.replace(old, new))
        except ValueError:
            continue
        raise ValueError(f"mutation went undetected: {old}")
    print("PASS project source checks and six rejected in-memory mutations")


def android(tree):
    sources = {}
    for path, pin in PINS.items():
        data = (tree/path).read_bytes()
        require(sha256(data).hexdigest() == pin, "re-audit "+path)
        sources[Path(path).stem] = data.decode()
    ordered(sources["NetworkPolicyManagerService"], "void setUidPolicy(int uid, int policy)",
            "if (!UserHandle.isApp(uid))", "cannot apply policy to UID")
    ordered(sources["Vpn"], "private SortedSet<Integer> getAppsUids(", "Process.toSdkSandboxUid(uid)",
            "void addUserToRanges(", "getAppsUids(allowedApplications, userId)",
            "getAppsUids(disallowedApplications, userId)", "ranges.add(createUidRangeForUser(userId))")
    ordered(sources["PermissionMonitor"], "void updateVpnLockdownUidRanges(",
            "intersectUids(affectedUidRanges, mAllApps)")
    ordered(sources["ConnectivityService"], "mNetd.networkRejectNonSecureVpn(",
            "mPermissionMonitor.updateVpnLockdownUidRanges(")
    ordered(sources["netd"], "return permissions ? *permissions : BPF_PERMISSION_INTERNET;",
            "bpf_owner_firewall_match(uid) == PASS")

    def constant(source, name):
        return int(re.search(r"\b"+name+r" = (\d+);", sources[source]).group(1))

    first = constant("Process", "FIRST_APPLICATION_UID")
    last = constant("Process", "LAST_APPLICATION_UID")
    offset = constant("Process", "FIRST_SDK_SANDBOX_UID") - first
    owner = range(constant("UserHandle", "PER_USER_RANGE"))
    # Model Vpn.addUserToRanges with synthetic package resolution and one Owner.
    # Check the resulting intervals against independent expected membership.
    apps = {"desktop": first+31, "terminal": first+32, "termux": first+48}
    installed = set(apps.values())
    native = {65532, 65534}
    require(all(uid in owner and uid > last for uid in native), "review app classification")

    def intervals(names, include):
        ids = {apps[name] for name in names if name in apps}
        uids = sorted(ids | {uid + offset for uid in ids if first <= uid <= last})
        start = 0
        for uid in uids:
            if include:
                yield range(uid, uid+1)
            else:
                yield range(start, uid)
                start = uid+1
        if not include:
            yield range(start, owner.stop)

    for include in (True, False):
        for names in (["terminal"], ["desktop", "termux"], ["desktop", "terminal"], ["absent"]):
            ranges = list(intervals(names, include))
            for uid in installed | native | {uid+10000 for uid in installed} | {0, 99999}:
                listed = any(name in names and uid in (app, app+10000) for name, app in apps.items())
                require(any(uid in r for r in ranges) == (listed == include),
                        "VPN range model or SDK offset changed")
            require(not any(100000 in r for r in ranges), "next user included")
    require(not native.intersection(installed), "unexpected native UID in installed app IDs")
    print(f"PASS {len(PINS)} frozen source pins and synthetic Owner range assumptions")


if __name__ == "__main__":
    if len(sys.argv) > 2:
        sys.exit("Usage: python3 -IB check.py [FROZEN_ANDROID_ROOT]")
    project()
    if len(sys.argv) == 2:
        android(Path(sys.argv[1]))
    else:
        print("SKIP Android audit (supply the frozen Android source root)")
