"""Compare the full Owner, Tailscale and default network build to a routing or default network update."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import runpy
import subprocess
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
LINK = runpy.run_path(str(HERE.parent / "tailscale-link/verify_apk.py"))
OWNER = LINK["OWNER"]
check = OWNER["check"]
DEFINITION = b"Lcom/android/settings/datausage/TiroDefaultNetwork;"
BASE = {"string/tiro_default_" + k for k in
           ("title", "unknown", "unavailable", "vpn", "non_vpn", "blocked")}
ROUTES = {"string/tiro_default_vpn_" + k for k in ("ipv4", "ipv6", "both", "neither")}
STRINGS = BASE | ROUTES
A, S, KEY = (LINK[k] for k in ("ANDROID", "SETTINGS", "KEY"))
ROW = (
    '            E: Preference\n'
    f'              {A}persistent(0x0101000d)=false\n'
    f'              {A}title(0x010101e1)=@string/tiro_default_title\n'
    f'              {A}selectable(0x010101e6)=false\n'
    f'              {KEY}"tiro_default_network" (Raw: "tiro_default_network")\n'
    f'              {S}isPreferenceVisible(attr/isPreferenceVisible)=false\n'
    f'              {S}searchable(attr/searchable)=false\n'
)


def compare_tables(old, new, previous_default=False):
    before, trees = old
    after, (manifest, app, usage, nubia) = new
    names = [item.attrib["name"] for item in ET.parse(HERE / "tiro_default_network.xml").getroot()]
    check(len(names) == len(STRINGS) and {"string/" + key for key in names} == STRINGS
          and STRINGS <= after, "default network names")
    check(usage.count(ROW) == 1, "unexpected default network preference attributes")
    keys = re.findall(re.escape(KEY) + r'"([^"]+)"', usage)
    check(keys.count("tiro_default_network") == keys.count("tiro_vpn_settings") == 1
          and keys.index("tiro_vpn_settings") == keys.index("tiro_default_network") + 1,
          "unexpected default network row order")
    if previous_default:
        check(BASE <= before and before.isdisjoint(ROUTES) and after == before | ROUTES,
              "unexpected route string delta")
        check(trees == new[1], "manifest or layouts changed")
        return
    check(before.isdisjoint(STRINGS), "wrong routing baseline")
    LINK["compare_tables"](old, (after - STRINGS, (manifest, app, usage.replace(ROW, ""), nubia)))


def compare_archives(old, new, previous_default=False):
    refs, declared, payload = old
    refs2, declared2, payload2 = new
    if previous_default:
        check(DEFINITION in refs & declared and refs == refs2 and declared == declared2
              and payload == payload2, "unexpected DEX types, definitions or ZIP inventory")
        return
    check(DEFINITION not in refs | declared and DEFINITION in declared2 & refs2,
          "unexpected default network definition")
    LINK["compare_archives"](old, (refs2 - {DEFINITION}, declared2 - {DEFINITION}, payload2))
    print("Including default network", len(declared2), "classes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--previous-default", action="store_true",
                        help="baseline already contains the original default network row")
    args = parser.parse_args()
    files = (args.previous, args.candidate)
    for apk in files:
        subprocess.run([args.tools / "zipalign", "-c", "-p", "4", apk], check=True, timeout=60)
        print("APK SHA-256", sha256(apk.read_bytes()).hexdigest(), flush=True)
    compare_archives(*(OWNER["archive"](apk) for apk in files), previous_default=args.previous_default)
    compare_tables(*(OWNER["dump"](args.tools / "aapt2", apk) for apk in files),
                   previous_default=args.previous_default)
    delta = "4 string names, unchanged rows" if args.previous_default else "28 string names, 5 rows"
    print("PASS manifest, ZIP, alignment, VPN and Nubia checks,", delta)
    print("Verify signatures separately. Runtime behavior requires a device.")


if __name__ == "__main__":
    main()
