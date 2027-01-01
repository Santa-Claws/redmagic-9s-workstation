"""Replay netd's UID routing rule builders in memory on a Linux C++17 host."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile


PINS = {
    "packages/modules/Connectivity/service/src/com/android/server/ConnectivityService.java":
        "306c3feac721d618598324e54a4d55081594ac76ac82634a62e208814867855b",
    "system/netd/include/Fwmark.h":
        "74cff60cf0e3228994b646584706cc0c106ccbe1b2ae3f3ee1572c703e2b93db",
    "system/netd/include/Permission.h":
        "c3763af97dc0a35e4bceaf233bf5a217641f5dcc031813e8e84f5be04d055ae7",
    "system/netd/server/NetdConstants.h":
        "34710414f883e2a70b2e54f117a57d141175fb711907b0fcdd52c0520a2df842",
    "system/netd/server/NetlinkCommands.h":
        "484b08898ccf38155e8bf408d455784281d30510f479bab733e86f6c393941fe",
    "system/netd/server/RouteController.h":
        "2f7e289a349ecc54a72aa04f988bee622a6e5f716b8acc94f1972e7d36d456e1",
    "system/netd/server/RouteController.cpp":
        "4b296037811d79770c202be1a0b749dce0690a66ea1bc57f1b01dafb2505efe6",
}


def replay(tree, work):
    files = {}
    for path, digest in PINS.items():
        data = (tree / path).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit("Re-audit changed routing input " + path)
        files[Path(path).name] = data.decode().splitlines(keepends=True)

    def lines(name, first, last):
        return "".join(files[name][first - 1:last])

    for name in ("Fwmark.h", "Permission.h"):
        (work / name).write_text("".join(files[name]))
    # One-based inclusive ranges. Stop at sendNetlinkRequest, which the fixture implements.
    excerpts = [
        lines("NetdConstants.h", 47, 47), lines("NetdConstants.h", 56, 56),
        lines("NetlinkCommands.h", 29, 29), lines("NetlinkCommands.h", 37, 37),
        lines("RouteController.h", 34, 85),
    ]
    for number in (1031, 1051):
        order = lines("ConnectivityService.java", number, number)
        excerpts.append(order.replace("static final int", "constexpr int"))
    for start, end in (
        (75, 82), (89, 101), (115, 118),  # Families, interfaces, attributes
        (241, 365),                        # padInterfaceName and both modifyIpRule overloads
        (520, 543), (824, 850), (1036, 1051),  # VPN, physical and prohibition rules
    ):
        excerpts.append(lines("RouteController.cpp", start, end))
    (work / "rules.inc").write_text("\n".join(excerpts))
    fixture = Path(__file__).with_name("Rules.cpp.in").read_text()
    subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                    "-Wno-missing-field-initializers", "-o", "replay", "-x", "c++", "-"],
                   input=fixture, text=True, cwd=work, env=dict(os.environ, TMPDIR=str(work)),
                   check=True, timeout=30)
    subprocess.run(["./replay"], cwd=work, check=True, timeout=5)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python3 -IB test.py ANDROID_SOURCE_ROOT SCRATCH_DIRECTORY")
    with tempfile.TemporaryDirectory(dir=Path(sys.argv[2]).resolve()) as tmp:
        replay(Path(sys.argv[1]), Path(tmp))
