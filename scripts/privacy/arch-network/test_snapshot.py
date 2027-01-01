"""Run the real snapshot under a synthetic Android shell. No ADB calls."""

from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("snapshot.sh").read_text()
DOUBLES = r"""
getprop() {
    case "$1" in
        ro.product.device) echo NX769J ;;
        ro.lineage.version) echo 23.2-TEST-tiro ;;
    esac
}
getenforce() { echo Enforcing; }
am() { echo 0; }
cmd() { cat package; }
dumpsys() { cat "$1"; }
ps() { cat tasks; }
"""
VPN = ("  NetworkAgentInfo{network{100}  handle{1}  ni{VPN CONNECTED extra: example} "
       " created 123  lp{Address: 192.0.2.1}  nc{[ Transports: WIFI|VPN "
       "Capabilities: INTERNET&VALIDATED TransportInfo: <sample> "
       "Uids: <{0-10019, 10021-99999}> OwnerUid: 10100 AdminUids: [10100]]}  factorySerialNumber=1")
DATA = {
    "package": """package:org.redmagicworkstation.desktop uid:10001
package:org.redmagicworkstation.archterminal uid:10020
package:app.trierarch uid:10235
package:com.tailscale.ipn uid:10100
package:unrelated.example uid:11749
""",
    "connectivity": f"Current Networks:\n{VPN}\n\nStatus for known UIDs:\n",
    "netpolicy": """Policy for UIDs:
  UID=10020 policy=65536 (REJECT_CELLULAR)
  UID=11749 policy=4 (ALLOW_METERED_BACKGROUND)
Power save whitelist app ids:
  Other entries
Status for all known UIDs:
""",
    "tasks": """ UID STAT NAME
10001 S org.redmagicworkstation.desktop
10001 S libproot.so
10001 Z [libproot.so]
10001 R Hyprland
11749 S Hyprland
11749 S unrelated.example
10235 S app.trierarch
""",
}
EXPECTED = """Desktop tailscale_uid=included policy=0x0 live=3 exited=1 proot=1 hyprland=1
Terminal tailscale_uid=outside policy=0x10000 live=0 exited=0 proot=0 hyprland=0
Trierarch tailscale_uid=included policy=0x0 live=1 exited=0 proot=0 hyprland=0
Termux absent
"""


class Snapshot(unittest.TestCase):
    def run_sample(self, changes=None, mocks=DOUBLES, expected=None):
        with tempfile.TemporaryDirectory() as tmp:
            for key, value in {**DATA, **(changes or {})}.items():
                (Path(tmp) / key).write_text(value)
            result = subprocess.run(["/bin/sh", "-s"], text=True, input=mocks + SCRIPT,
                                    cwd=tmp, capture_output=True, timeout=4,
                                    env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout, expected or "")
        self.assertEqual(result.returncode == 0, expected is not None)

    def test_snapshot(self):
        self.run_sample(expected=EXPECTED)
        singleton = DATA["connectivity"].replace("Uids: <{0-10019, 10021-99999}>", "Uid: 10001")
        self.run_sample({"connectivity": singleton},
                        expected=EXPECTED.replace("Trierarch tailscale_uid=included",
                                                  "Trierarch tailscale_uid=outside"))
        self.run_sample({"connectivity": singleton.replace("Uid: 10001", "Uids: <{}>")},
                        expected=EXPECTED.replace("included", "outside"))
        self.run_sample({"package": DATA["package"] + "package:com.termux uid:10055\n"},
                        expected=EXPECTED.replace("Termux absent",
                            "Termux tailscale_uid=included policy=0x0 live=0 exited=0 proot=0 hyprland=0"))

    def test_reject_incomplete_ambiguous_or_wrong(self):
        cases = [
            ("package", "uid:11749", "uid:10001"),
            ("package", "uid:11749", "uid:10100"),
            ("package", "uid:10020", "uid:20100"),
            ("package", "com.tailscale.ipn", "other.vpn"),
            ("tasks", "UID STAT NAME", "UID STAT CMD"),
            ("connectivity", VPN, ""),
            ("connectivity", VPN, VPN + "\n" + VPN),
            ("connectivity", "VPN CONNECTED", "VPN DISCONNECTED"),
            ("connectivity", "WIFI|VPN", "WIFI"),
            ("connectivity", " created ", " destroyed "),
            ("connectivity", "OwnerUid: 10100", "OwnerUid: 10101"),
            ("connectivity", "0-10019", "0-99999"),
            ("connectivity", "0-10019", "0-2147483648"),
            ("connectivity", "0-10019", "2-1"),
            ("connectivity", "0-10019", "0-"),
            ("connectivity", "Uids:", "AllowedUids:"),
            ("connectivity", "Status for known UIDs:", ""),
            ("netpolicy", "Status for all known UIDs:", ""),
            ("netpolicy", "UID=11749", "UID=10020"),
            ("netpolicy", "policy=65536", "policy=-1"),
            ("netpolicy", "policy=65536", "policy=065536"),
            ("netpolicy", "Other entries", "UID=10001 policy=4 (extra)"),
        ]
        for key, old, new in cases:
            with self.subTest(key=key, old=old, new=new):
                self.assertIn(old, DATA[key])
                self.run_sample({key: DATA[key].replace(old, new)})
        for bad in [DOUBLES.replace("Enforcing", "Permissive"),
                    DOUBLES.replace("NX769J", "another"),
                    DOUBLES.replace("echo 0", "echo 10"),
                    DOUBLES.replace("cat package", """cat package
if [ -e changed ];then echo 'package:com.termux uid:10123';fi
touch changed"""),
                    DOUBLES.replace('cat "$1"', """if [ -e "seen-$1" ]; then
   sed 's/policy=65536/policy=1/;s/0-10019/0-10020/' "$1"
else cat "$1"; fi
touch "seen-$1" """)]:
            self.run_sample(mocks=bad)


if __name__ == "__main__":
    unittest.main()
