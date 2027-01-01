"""Run inside the offline lab via its trusted serial adapter. Never starts host ADB."""
import argparse
import base64
import hashlib
from pathlib import Path
import re
import subprocess

BASE = "org.redmagicworkstation.guest."
GUARD = r"""
set -euo pipefail
test "$(id -u)" = 1000
test "$HOME" = /opt/lab/home
test "$(ls /sys/class/net)" = lo
test -z "$(ip route show default)"
test "$(bin/adb devices | tail -n +2)" = $'127.0.0.1:6520\tdevice'
a() { timeout 12 bin/adb -s 127.0.0.1:6520 "$@"; }
d() { a shell -n "$@"; }
test "$(d getprop ro.build.fingerprint)" = 'generic/aosp_cf_x86_64_only_phone/vsoc_x86_64_only:16/BP4A.251205.006/14654133:userdebug/test-keys'
test "$(d getprop sys.boot_completed)" = 1
test "$(d getenforce)" = Enforcing
test "$(d am get-current-user)" = 0
v=org.redmagicworkstation.guest.vpn
c=org.redmagicworkstation.guest.client
"""


def guest(code):
    result = subprocess.run(["bash", "offline/ctl", args.instance, "lab", "35"],
                            text=True, input=GUARD + code, stdout=subprocess.PIPE, timeout=40)
    if result.returncode:
        raise RuntimeError(result.stdout[-900:] or "Controller check failed")
    return result.stdout.strip()


def install(directory):
    guest("""d dumpsys connectivity | grep 'Active default network: none'
test -z "$(d pm list packages -u --user 0 org.redmagicworkstation.guest)"
""")
    for name in ("client", "vpn"):
        path = directory / (name + ".apk")
        if path.is_symlink() or not 0 < path.stat().st_size < 65536:
            raise ValueError("Unexpected APK input")
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        # The APK stays in the controller's tmpfs. No USB, TCP forwarding or host mounts.
        output = guest(f"""apk=$(mktemp --suffix=.apk)
base64 -d >"$apk" <<'PAYLOAD'
{base64.encodebytes(data).decode()}PAYLOAD
test "$(sha256sum "$apk" | cut -d' ' -f1)" = {digest}
a install --user 0 -t "$apk" </dev/null
""")
        if not output.endswith("Success"):
            raise RuntimeError(output)
        print(f"{name} installed with SHA-256 {digest}")


def identities():
    listing = guest("d pm list packages -U --user 0 org.redmagicworkstation.guest")
    uids = {}
    for line in listing.splitlines():
        match = re.fullmatch("package:" + re.escape(BASE) + r"(client|vpn) uid:(1[0-9]{4})", line)
        if not match:
            raise ValueError("Unexpected app under the test namespace")
        uids[match[1]] = match[2]
    if set(uids) != {"client", "vpn"} or len(set(uids.values())) != 2:
        raise ValueError("Expected two separate Owner app UIDs")
    print("Owner UIDs", uids)
    return uids


def change(mode):
    result = guest(f'd am start -W --user 0 -n "$v/.Consent" --es mode {mode}')
    if "Status: ok" not in result:
        raise RuntimeError(result)


def probe(label, uid, prefix, expected):
    # Require the tunnel to stay connected through the omission step as well.
    route = "none" if prefix is None else f"10.156.{prefix}.0/24"
    output = guest(r"""
for i in {1..25}; do
  state=$(d dumpsys connectivity)
  vpn=$(grep -F 'VPN CONNECTED extra: VPN:org.redmagicworkstation.guest.vpn}' <<<"$state" || true)
  if [[ ROUTE == none ]]; then
    if [[ -z "$vpn" && "$state" = *'Active default network: none'* ]]; then break; fi
  elif [[ "$vpn" = *'ROUTE -> 0.0.0.0 tun'* ]]; then
    break
  fi
  if [[ $i = 25 ]]; then echo 'VPN state did not converge'; exit 1; fi
  sleep 0.2
done
d am broadcast --user 0 --receiver-foreground --include-stopped-packages -n "$c/.Probe"
""".replace("ROUTE", route))
    match = re.search(r'data="([^"]+)"', output)
    if not match or match[1] != f"uid={uid} {expected}":
        raise RuntimeError(f"{label} unexpected result {output}")
    print(label, "route=" + route, match[1], flush=True)


def main():
    if not re.fullmatch("[a-zA-Z0-9_-]+", args.instance):
        raise ValueError("Invalid instance")
    unreachable = "default=none loop=echo a=ENETUNREACH b=ENETUNREACH"
    if args.request:
        install(args.request)
        uid = identities()["client"]
        probe("before", uid, None, unreachable)
        change("a")
        focus = guest("d dumpsys window | grep mCurrentFocus")
        if "com.android.vpndialogs/com.android.vpndialogs.ConfirmDialog" not in focus:
            raise RuntimeError("Expected the Android VPN confirmation dialog")
        print("Review the system prompt for Guest split VPN inside the isolated guest.")
        return
    uid = identities()["client"]
    # Measure stable, independent configurations. A route update in place can race
    # teardown of the preceding interface even after dumpsys lists the new route.
    for mode, label, prefix, expected in (
        ("a", "included", 17, "default=vpn loop=echo a=echo b=ENETUNREACH"),
        ("b", "swapped", 18, "default=vpn loop=echo a=ENETUNREACH b=echo"),
        ("omit", "omitted", 17, unreachable),
    ):
        if mode != "a":
            change(mode)
        try:
            probe(label, uid, prefix, expected)
        finally:
            change("off")
        probe("disconnected", uid, None, unreachable)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    step = parser.add_mutually_exclusive_group(required=True)
    step.add_argument("--request", type=Path, help="Verified private build directory")
    step.add_argument("--check", action="store_true", help="After reviewing and accepting in Android")
    args = parser.parse_args()
    main()
