"""Replay selected pinned Android 16 policy and VPN callbacks on a JDK 17+ host."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

BASE = "frameworks/base/"
SERVER = "packages/modules/Connectivity/service/src/com/android/server/"
PINS = {
    BASE + "core/java/android/net/NetworkPolicyManager.java":
        "fdcf908dbf7caf3ce64c63d32a547e2086229b702eaa9260a32b60818db8c0fa",
    BASE + "services/core/java/com/android/server/net/NetworkPolicyManagerService.java":
        "649ac27c3635c13fa3fbc7aceeb068d5e43711f740d73db68a1a2d515b51a19e",
    SERVER + "ConnectivityService.java":
        "306c3feac721d618598324e54a4d55081594ac76ac82634a62e208814867855b",
    SERVER + "connectivity/PermissionMonitor.java":
        "a3b7cf85411cb2b525f34d900cf3ab0b8c1b5eadf190ca74b1aeae84e9fca59d",
}


def main(tree):
    sources = {}
    for name, pin in PINS.items():
        data = (tree / name).read_bytes()
        if sha256(data).hexdigest() != pin:
            sys.exit("Re-audit changed input: " + name)
        sources[Path(name).stem] = data.decode().splitlines(keepends=True)

    def lines(name, first, last):
        return "".join(sources[name][first-1:last])

    # One-based inclusive excerpts. Only keep the policy store and VPN-specific
    # portions of the setters. Keep the complete UID deletion method.
    policy = "NetworkPolicyManagerService"
    conn = "ConnectivityService"
    pm = "PermissionMonitor"
    excerpts = [
        lines("NetworkPolicyManager", 80, 113),
        lines(policy, 3419, 3421), lines(policy, 3424, 3436),
        lines(policy, 3439, 3450) + "}", lines(policy, 3489, 3494) + "}",
        lines(policy, 5661, 5687),
        # Skip debug logging, netd and network agent notifications.
        lines(conn, 8443, 8443) + lines(conn, 8448, 8456)
        + lines(conn, 8465, 8467) + lines(conn, 8481, 8482),
        lines(pm, 280, 310), lines(pm, 833, 842), lines(pm, 1156, 1217),
    ]
    java = Path(__file__).with_name("Replay.java.in").read_text()
    java = java.replace("/*EXCERPTS*/", "\n".join(excerpts))
    java = java.replace("/*INIT*/", lines(policy, 1231, 1231))
    java = java.replace("/*ADD*/", lines(pm, 940, 941))
    java = java.replace("/*REMOVE*/", lines(pm, 991, 991))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "Replay.java"
        path.write_text(java)
        subprocess.run(["java", "-Xmx96m", "-XX:ActiveProcessorCount=1",
                        "--source", "17", str(path)], cwd=tmp, check=True, timeout=30)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 test.py ANDROID_SOURCE_ROOT")
    main(Path(sys.argv[1]))
