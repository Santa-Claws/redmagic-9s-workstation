"""Audit the expanded rows against the preceding Settings package and known rollback."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as ET
from runpy import run_path
from subprocess import run

HERE = Path(__file__).resolve().parent
stage = run_path(str(HERE / "stage.py"))
default = run_path(str(HERE.parent / "default-network/verify_apk.py"))
owner, check = default["OWNER"], default["check"]
NAMES = {("L" + (stage["PREFIX"] + row[2]).replace(".", "/") + ";").encode()
         for row in stage["ROWS"]}


def normalize(table):
    names, (manifest, app, usage, nubia) = table
    for (key, old, new), expected in zip(stage["ROWS"], (default["ROW"], default["LINK"]["ROW"]),
                                         strict=True):
        replacement = expected.replace("E: " + old + "\n", "E: " + stage["PREFIX"] + new + "\n")
        check(key in expected and expected != replacement and usage.count(replacement) == 1,
              "unexpected expanded row " + key)
        usage = usage.replace(replacement, expected)
    return names, [manifest, app, usage, nubia]


def expected_strings():
    wanted = {}
    for source in ("owner-settings/tiro_owner_privacy.xml", "tailscale-link/tiro_tailscale.xml",
                   "default-network/tiro_default_network.xml"):
        for value in ET.parse(HERE.parent / source).iter("string"):
            name = "string/" + value.attrib["name"]
            check(name not in wanted and len(value) == 0, "duplicate or non-plain text")
            wanted[name] = value.text.replace(r"\n", "\n")
    check(len(wanted) == 45, "review changed string inventory")
    return wanted


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("rollback", type=Path, help="routing-only baseline")
    p.add_argument("previous", type=Path, help="complete coverage build before row expansion")
    p.add_argument("candidate", type=Path)
    p.add_argument("--tools", type=Path, required=True)
    args = p.parse_args()
    files = (args.rollback, args.previous, args.candidate)
    for file in files:
        run([args.tools / "zipalign", "-c", "-p", "4", file], check=True, timeout=60)
        print("APK SHA-256", sha256(file.read_bytes()).hexdigest(), flush=True)
    strings = expected_strings()
    inspect = run_path(str(HERE.parent / "vpn-require/verify_apk.py"))
    inspect["check_strings"](args.tools / "aapt2", args.candidate, strings)
    print("Matched all", len(strings), "default strings", flush=True)
    backup, before, after = map(owner["archive"], files)
    r, d, z = before
    check(NAMES.isdisjoint(r | d) and after == (r | NAMES, d | NAMES, z),
          "unexpected referenced types, definitions or ZIP delta")
    default["compare_archives"](backup, before, coverage=True)
    backup, before, after = (owner["dump"](args.tools / "aapt2", f) for f in files)
    check(before == normalize(after), "unexpected layouts, manifest or resource names")
    default["compare_tables"](backup, before, retained=True, prefixes=True, hints=True, coverage=True)
    print("PASS two expanded rows, class inventory and previous rollback comparisons.")
    print("Check translations, trust, signing and behavior separately.")


if __name__ == "__main__":
    main()
