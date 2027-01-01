"""Check the optional, disabled Require VPN Settings experiment against the prefix build."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import runpy
import subprocess
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE.parent / "default-network/verify_apk.py"))
OWNER, check = BASE["OWNER"], BASE["check"]
A, S, KEY = (BASE[k] for k in ("A", "S", "KEY"))
ROW = (
    '            E: Preference\n'
    f'              {A}persistent(0x0101000d)=false\n'
    f'              {A}title(0x010101e1)=@string/tiro_require_title\n'
    f'              {KEY}"tiro_require_vpn" (Raw: "tiro_require_vpn")\n'
    f'              {A}summary(0x010101e9)=@string/tiro_require_summary\n'
    f'              {S}isPreferenceVisible(attr/isPreferenceVisible)=false\n'
    f'              {S}searchable(attr/searchable)=false\n'
)
CLASSES = {b"Lcom/android/settings/datausage/TiroRequireVpn" + end for end in (
    b";", b"-IA;", b"$Target;", b"$Target$$ExternalSyntheticRecord0;",
    b"$Target$$ExternalSyntheticRecord1;", b"$$ExternalSyntheticLambda0;", b"$$ExternalSyntheticLambda1;",
    b"$$ExternalSyntheticLambda2;", b"$$ExternalSyntheticLambda3;")}
CLASSES.update(b"Lcom/android/settings/datausage/AppDataUsage$$ExternalSyntheticLambda%d;" % n
               for n in (1, 2))


RETIRED = {b"Lcom/android/settings/notification/modes/CircularIconsView$Icons$$ExternalSyntheticRecord1;"}
SERVICE = {b"[Landroid/content/pm/ServiceInfo;"}


def compare_tables(old, new):
    before, views = old
    after, usage = new
    before, after = set(before.values()), set(after.values())
    strings = {"string/" + el.attrib["name"]: el.text.replace("\\n", "\n")
               for el in ET.parse(HERE / "tiro_require_vpn.xml").getroot()}
    check(BASE["STRINGS"] | BASE["PREFIXES"] | BASE["RETAINED"] <= before, "wrong baseline")
    check(len(strings) == 8 and before.isdisjoint(strings) and after == before | strings.keys(),
          "unexpected resource names")
    check(usage.count(ROW) == 1, "unsafe row")
    keys = re.findall(re.escape(KEY) + r'"([^"]+)"', usage)
    check(keys.count("tiro_require_vpn") == keys.count("unrestricted_data_saver") == 1
          and keys.index("tiro_require_vpn") + 1 == keys.index("unrestricted_data_saver"), "row position")
    check(views == usage.replace(ROW, ""), "app data layout changed")
    return strings


def check_strings(tool, apk, strings):
    # Stream the large resource table and keep just these default-locale values.
    found, key = {}, None
    with subprocess.Popen([tool, "dump", "resources", apk], stdout=subprocess.PIPE,
                          encoding="utf-8") as process:
        for line in process.stdout:
            if line.startswith("    resource "):
                key = line.split()[2]
                if key in strings:
                    check(key not in found, "duplicate string")
                    found[key] = []
            elif line.startswith(("      (en-rXA", "      (ar-rXB")):
                key = None
            elif key in strings:
                found[key].append(line.removeprefix("      ").rstrip("\n"))
        check(process.wait(timeout=60) == 0, "resource dump failed")
    check({k: "\n".join(v) for k, v in found.items()}
          == {k: f'() "{v}"' for k, v in strings.items()}, "compiled warning text mismatch")


def dump(tool, apk):
    def run(*args):
        return subprocess.check_output([tool, "dump", *args, apk], encoding="utf-8", timeout=120)
    ids = OWNER["resources"](run("resources", "--no-values"))
    usage = OWNER["normalize"](run("xmltree", "--file", OWNER["DOCS"][2]), ids)
    return ids, usage


def compare_archives(files, tables):
    old, new = (OWNER["archive"](apk) for apk in files)
    check(CLASSES.isdisjoint(old[0] | old[1]) and CLASSES <= new[0] & new[1],
          "wrong Require VPN DEX additions")
    check(RETIRED <= old[0] & old[1] and RETIRED.isdisjoint(new[0] | new[1])
          and SERVICE.isdisjoint(old[0]) and SERVICE <= new[0], "unexpected synthetic or SDK refs")
    BASE["compare_archives"]((old[0] - RETIRED, old[1] - RETIRED, old[2]),
                             (new[0] - CLASSES - SERVICE, new[1] - CLASSES, new[2]),
                             previous_default=True)
    # Inserting string names shifts AAPT2 IDs. Allow only a mapped typed
    # reference to the same string in otherwise byte-identical compiled XML.
    def le(key):
        return int(key, 16).to_bytes(4, "little")
    dest = {name: le(key) for key, name in tables[1][0].items()}
    shifts = {le(key): dest[name] for key, name in tables[0][0].items()
              if name.startswith("string/") and dest[name] != le(key)}
    with ZipFile(files[0]) as a, ZipFile(files[1]) as b:
        for name in sorted(old[2] - set(OWNER["DEX"]) - {"resources.arsc", OWNER["DOCS"][2]}):
            before, after = a.read(name), b.read(name)
            if before != after and name.endswith(".xml"):
                before = re.sub(rb"(?<=\x08\x00\x00\x01)..\x13\x7f",
                                lambda m: shifts.get(m[0], m[0]), before, flags=re.S)
            check(before == after, "changed payload " + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--tools", type=Path, required=True)
    args = parser.parse_args()
    files = (args.previous, args.candidate)
    hashes = [sha256(path.read_bytes()).hexdigest() for path in files]
    check(hashes[0] != hashes[1], "unchanged APK")
    for apk, digest in zip(files, hashes):
        subprocess.run([args.tools / "zipalign", "-c", "-p", "4", apk], check=True, timeout=60)
        print("APK SHA-256", digest, flush=True)
    tool = args.tools / "aapt2"
    tables = [dump(tool, apk) for apk in files]
    strings = compare_tables(*tables)
    compare_archives(files, tables)
    check_strings(tool, args.candidate, strings)
    print("PASS alignment, manifest, one hidden action, eight strings, DEX inventory and payload")
    print("Host comparison only. Does not approve signing, installation or activation.")


if __name__ == "__main__":
    main()
