"""Check the combined Owner and Tailscale Settings build against the routing APK."""
import argparse
import hashlib
from pathlib import Path
import re
import runpy
import subprocess
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
OWNER = runpy.run_path(str(HERE.parent / "owner-settings" / "verify_apk.py"))
check = OWNER["check"]
TS = b"Lcom/android/settings/datausage/TiroTailscale"
DEFINITIONS = {TS + suffix for suffix in (b";", b"$$ExternalSyntheticLambda0;")}
HEX = b"Ljava/util/HexFormat;"
STRINGS = {"string/tiro_ts_" + k for k in ("title", "summary", "missing")}
ANDROID = "A: http://schemas.android.com/apk/res/android:"
SETTINGS = "A: http://schemas.android.com/apk/res-auto:"
KEY = ANDROID + "key(0x010101e8)="
ROW = (
    '            E: com.android.settingslib.RestrictedPreference\n'
    f'              {ANDROID}icon(0x01010002)=@drawable/ic_vpn_key\n'
    f'              {ANDROID}persistent(0x0101000d)=false\n'
    f'              {ANDROID}title(0x010101e1)=@string/tiro_ts_title\n'
    f'              {KEY}"tiro_tailscale_settings" (Raw: "tiro_tailscale_settings")\n'
    f'              {ANDROID}summary(0x010101e9)=@string/tiro_ts_summary\n'
    f'              {SETTINGS}isPreferenceVisible(attr/isPreferenceVisible)=false\n'
    f'              {SETTINGS}searchable(attr/searchable)=false\n'
    f'              {SETTINGS}useAdminDisabledSummary(attr/useAdminDisabledSummary)=true\n'
    f'              {SETTINGS}userRestriction(attr/userRestriction)="no_config_vpn" (Raw: "no_config_vpn")\n'
)


def compare_tables(old, new):
    before, _ = old
    after, (manifest, app, usage, nubia) = new
    expected = {"string/" + item.attrib["name"]
                for item in ET.parse(HERE / "tiro_tailscale.xml").getroot()}
    check(expected == STRINGS and before.isdisjoint(STRINGS) and STRINGS <= after,
          "unexpected Tailscale string names")
    check(usage.count(ROW) == 1, "unexpected Tailscale preference attributes")
    keys = re.findall(re.escape(KEY) + r'"([^"]+)"', usage)
    check(keys.count("tiro_tailscale_settings") == keys.count("tiro_vpn_settings") == 1
          and keys.index("tiro_tailscale_settings") == keys.index("tiro_vpn_settings") + 1,
          "unexpected VPN row order")
    OWNER["compare_tables"](old, (after - STRINGS, (manifest, app, usage.replace(ROW, ""), nubia)))


def compare_archives(old, new):
    refs, declared, _ = old
    refs2, declared2, payload2 = new
    check(not (DEFINITIONS & (refs | declared)) and DEFINITIONS <= declared2,
          "unexpected Tailscale class inventory")
    check(HEX in refs2 and HEX not in refs | declared | declared2,
          "unexpected HexFormat dependency")
    # Let the Owner verifier check every remaining change. Strip only the two
    # expected local classes and the new platform reference.
    OWNER["compare_archives"](old, (refs2 - DEFINITIONS - {HEX}, declared2 - DEFINITIONS, payload2))
    print("Including shortcut", len(declared2), "classes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--tools", type=Path, required=True)
    args = parser.parse_args()
    files = (args.previous, args.candidate)
    for apk in files:
        subprocess.run([args.tools / "zipalign", "-c", "-p", "4", apk], check=True, timeout=60)
        print("APK SHA-256", hashlib.sha256(apk.read_bytes()).hexdigest(), flush=True)
    compare_archives(*(OWNER["archive"](apk) for apk in files))
    before, after = (OWNER["dump"](args.tools / "aapt2", apk) for apk in files)
    compare_tables(before, after)
    names = len(after[0] - before[0])
    print(f"PASS manifest, ZIP inventory, alignment, {names} string names, 4 rows, VPN and Nubia layouts")
    print("Use apksigner separately for signed builds. Runtime behavior requires a device.")


if __name__ == "__main__":
    main()
