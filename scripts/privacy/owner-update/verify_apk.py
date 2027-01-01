"""Offline comparison of the installed routing update and the cumulative Owner candidate."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import re
from runpy import run_path
from subprocess import PIPE, Popen, check_output, run
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
summary = run_path(str(HERE.parent / "owner-summary/verify_apk.py"))
owner, check, wrap = (summary[k] for k in ("owner", "check", "wrap"))
default = wrap["default"]
# Bind the comparison to the reviewed payload, even when its APK signature changes.
# Disassembly alone misses some annotations and raw instruction data.
PINS = {
    "resources.arsc": "26321e92e60bc5c367d28b1d514d526a342f1ae7e6d2abcc37d00ab60f12e006",
    "res/xml/app_info_settings.xml":
        "ae927b7b849f01a3d712fd345332ac0c55b2abc77beaf363ed8927ee7cc17f53",
    "res/xml/app_data_usage.xml":
        "8195a2d8ac17378bf65378c2ebcde0cb56e477583bc158dbc0ea67e7e6f8f7aa",
    "classes.dex": "4ceb116aa5dc806d12a67dad91e6bdeb3743e81323c3ef147f9003a53dd1c75d",
    "classes2.dex": "0ce6d318b96dfae3c1e48d5a5ed9c0a789cf1773a02fc13125054bca56f71b3f",
    "classes3.dex": "7419abcdf57e38456f5cff2cba71c25763757390cee786183bce47438040a67a",
}
MODIFIED = {"string/tiro_net_" + name for name in ("blocked", "require_vpn", "no_permission")}


def table(tool, apk):
    def dump(*args):
        return check_output([tool, "dump", *args, apk], text=True, timeout=90)

    ids = owner["resources"](dump("resources", "--no-values"))
    by_id = {k.encode(): v.encode() for k, v in ids.items()}
    idx = re.compile(rb"\b0x7f13[0-9a-f]{4}\b")
    hashes = {}
    current = None
    # Stream all configurations. Resolve references to renumbered string resources.
    with Popen([tool, "dump", "resources", apk], stdout=PIPE) as process:
        for line in process.stdout:
            if line.startswith(b"    resource "):
                if current:
                    hashes[current] = value.digest()
                current = line.split()[2].decode()
                check(current not in hashes, "duplicated resource")
                value = sha256()
            elif current and not line.startswith(b"  type "):
                if b"0x7f13" in line:
                    line = idx.sub(lambda m: by_id.get(m[0], m[0]), line)
                value.update(line)
        check(process.wait(timeout=90) == 0, "resource dump")
        hashes[current] = value.digest()
    check(set(hashes) == set(ids.values()), "table mismatch")
    trees = [owner["normalize"](dump("xmltree", "--file", doc), ids) for doc in owner["DOCS"]]
    return ids, hashes, trees


def check_tables(before, after):
    _, old, previous = before
    _, new, current = after
    names, trees = wrap["normalize"]((set(new), current))
    added = {"string/tiro_owner_access_" + key for key in ("title", "review", "message")}
    added.add(summary["HINT"])
    check(added <= names and added.isdisjoint(old), "unexpected access strings")
    default["compare_tables"]((set(old), previous), (names - added, trees),
                              retained=True, prefixes=True, hints=True, coverage=True)
    check(len(old) == 20861 and len(new) == 20917 and
          {k for k in old if old[k] != new[k]} == MODIFIED, "unrelated resource values changed")
    m = previous[0]
    counts = {k: m.count("E: " + k + "\n") for k in (
        "activity", "activity-alias", "provider", "receiver", "service", "uses-permission", "permission")}
    print("Unchanged manifest", counts, "explicit exports", m.count(":exported(0x01010010)=true"))
    print("PASS normalized screens, 56 new strings and three updated network strings", flush=True)


def payload(previous, candidate, tables, files):
    def little(key):
        return int(key, 16).to_bytes(4, "little")

    old, new = tables
    dest = {name: key for key, name in new.items()}
    moved = {little(key): little(dest[name]) for key, name in old.items() if key != dest[name]}
    check(len(moved) == 1309 and all(key[2:] == val[2:] == b"\x13\x7f"
                                   for key, val in moved.items()), "unexpected ID changes")
    # Android Res_value of size 8, reserved byte 0, TYPE_REFERENCE, local string ID.
    pattern = re.compile(rb"(?<=\x08\x00\x00\x01)..\x13\x7f", re.S)
    exact = shifted = 0
    with ZipFile(previous) as a, ZipFile(candidate) as b:
        for name in sorted(files - PINS.keys()):
            x, y = a.read(name), b.read(name)
            if x == y:
                exact += 1
            else:
                check(name.endswith(".xml") and
                      pattern.sub(lambda m: moved.get(m[0], m[0]), x) == y, "changed payload " + name)
                shifted += 1
    check((exact, shifted) == (3581, 138), "unexpected payload counts")
    print("PASS 3581 identical entries and 138 XML files with only typed reference moves", flush=True)


def compare(args):
    old, new = args.previous, args.candidate
    tool = args.tools / "aapt2"
    check(sha256(old.read_bytes()).hexdigest() == args.expected_baseline_sha256, "wrong routing rollback APK")
    print("Candidate SHA-256", sha256(new.read_bytes()).hexdigest(), flush=True)
    for apk in (old, new):
        run([args.tools / "zipalign", "-c", "-p", "4", apk], check=True, timeout=60)
    with ZipFile(new) as z:
        for name, digest in PINS.items():
            check(sha256(z.read(name)).hexdigest() == digest, "review new payload " + name)
    a, b = (owner["archive"](apk) for apk in (old, new))
    added = wrap["NAMES"] | summary["base"]["ADDED"]
    check(added <= b[1] and added.isdisjoint(a[0] | a[1]), "unexpected dialog or expanded rows")
    default["compare_archives"](a, (b[0] - added, b[1] - added, b[2]), coverage=True)
    before, after = (table(tool, apk) for apk in (old, new))
    check_tables(before, after)
    ids = before[0], after[0]
    payload(old, new, ids, a[2])
    strings = summary["expected_strings"]()
    network = HERE.parents[2] / "modules/nubia-settings/res/values/tiro_network.xml"
    for row in ET.parse(network).iter("string"):
        key = "string/" + row.attrib["name"]
        check(key not in strings and len(row) == 0, "duplicate or non-plain network text")
        strings[key] = row.text
    check(len(strings) == 65, "review changed string inventory")
    summary["base"]["review"]["check_strings"](tool, new, strings)
    print("PASS 65 default-locale strings", flush=True)
    run_path(str(HERE / "methods.py"))["compare"](args.dexdump, old, new, ids, (a[1], b[1]),
                                                 args.list_methods)
    print("Host review only. Verify signing, rollback and live behavior separately.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--expected-baseline-sha256", required=True,
                        help="independently verified rollback APK digest")
    parser.add_argument("--tools", type=Path, required=True, help="host aapt2 and zipalign directory")
    parser.add_argument("--dexdump", type=Path, required=True)
    parser.add_argument("--list-methods", action="store_true")
    compare(parser.parse_args())
