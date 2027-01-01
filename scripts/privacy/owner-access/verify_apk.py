"""Check the confirmation dialog candidate against the verified expanded Settings package."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from subprocess import run
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
wrap = run_path(str(HERE.parent / "settings-wrap/verify_apk.py"))
owner, check = wrap["owner"], wrap["check"]
review = run_path(str(HERE.parent / "vpn-require/verify_apk.py"))
ADDED = {b"Lcom/android/settings/applications/AppStorageSettings$$ExternalSyntheticLambda"
         + str(n).encode() + b";" for n in (3, 4, 5)}


def compare(previous, candidate, tools):
    for file in previous, candidate:
        run([tools / "zipalign", "-c", "-p", "4", file], check=True, timeout=60)
        print("APK SHA-256", sha256(file.read_bytes()).hexdigest(), flush=True)
    refs, defined, payload = owner["archive"](previous)
    check(wrap["NAMES"] <= defined and ADDED.isdisjoint(refs | defined), "unexpected starting package")
    check(owner["archive"](candidate) == (refs | ADDED, defined | ADDED, payload),
          "unexpected DEX type, definition or ZIP change")
    with ZipFile(candidate) as apk:
        data = apk.read("classes2.dex")
        check(all(name in data for name in (b"mOwnerAccessDialog", b"canReviewOwnerAccess",
                  b"isOwnerInstagram", b"reviewOwnerAccess", b"lambda$reviewOwnerAccess",
                  b"setFilterTouchesWhenObscured", b"isShowing",
                  b"clearUriPermissions", b"tiro_owner_access_title")), "missing dialog markers")
    print("Matched class inventory and dialog markers", flush=True)
    strings = wrap["expected_strings"]()
    values = list(ET.parse(HERE / "tiro_owner_access.xml").iter("string"))
    extra = {"string/" + row.attrib["name"]: row.text for row in values}
    check(len(values) == 3 and set(extra) == {"string/tiro_owner_access_" + key
          for key in ("title", "review", "message")} and strings.keys().isdisjoint(extra),
          "unexpected dialog text inventory")
    tool = tools / "aapt2"
    review["check_strings"](tool, candidate, strings | extra)
    names, layouts = owner["dump"](tool, previous)
    check(names.isdisjoint(extra) and owner["dump"](tool, candidate) == (names | extra.keys(), layouts),
          "unexpected resource names or compiled XML changes")
    print("PASS", len(strings) + len(extra), "strings, resource names, manifest and selected layouts")
    print("Verify package signatures, rollback and behavior separately.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("previous", type=Path, help="verified expanded row package")
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--tools", type=Path, required=True)
    x = cli.parse_args()
    compare(x.previous, x.candidate, x.tools)
