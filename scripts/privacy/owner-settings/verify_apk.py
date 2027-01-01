"""Compare two local Settings APKs from the pinned build, without signing or installing."""
import argparse
import hashlib
from pathlib import Path
import re
from struct import unpack_from
import subprocess
import xml.etree.ElementTree as ET
import zipfile
import zlib

HERE = Path(__file__).resolve().parent
DEX = ("classes.dex", "classes2.dex", "classes3.dex")
OWNER = b"Lcom/android/settings/applications/appinfo/Owner"
APP_CONTEXT = b"Lcom/google/android/appfunctions/AppFunctionContext;"
APP_SCHEMA = b"Lcom/google/android/appfunctions/schema/common/AppFunctionSchemaDefinition;"
ADDITIONS = {OWNER + suffix for suffix in (
    b"GrantSummary;", b"GrantSummary$State;", b"Privacy;", b"Privacy$1;",
    b"Privacy$$ExternalSyntheticLambda0;")}
KEYS = ("tiro_owner_contacts", "tiro_owner_media", "tiro_owner_all_files")
DOCS = ("AndroidManifest.xml", "res/xml/app_info_settings.xml",
        "res/xml/app_data_usage.xml", "res/xml/tiro_nubia.xml")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def dex_types(data):
    """Collect type references and class definitions from this build's standard DEX 039."""
    check(len(data) >= 112 and data[:8] == b"dex\n039\0", "unexpected DEX format")
    check(unpack_from("<III", data, 32) == (len(data), 112, 0x12345678), "DEX header")
    check(zlib.adler32(data[12:]) == unpack_from("<I", data, 8)[0], "DEX checksum")

    def table(field, stride):
        count, start = unpack_from("<II", data, field)
        check(count and start >= 112 and start % 4 == 0 and start + count * stride <= len(data),
              "DEX table bounds")
        return [unpack_from("<I", data, start + n * stride)[0] for n in range(count)]

    strings = table(56, 4)
    types = []
    for i in table(64, 4):
        check(i < len(strings), "type name index")
        start = strings[i]
        for _ in range(5):
            check(112 <= start < len(data), "type name bounds")
            start += 1
            if data[start - 1] < 128:
                break
        else:
            raise ValueError("invalid DEX string length")
        end = data.find(b"\0", start)
        check(end > start, "missing DEX type name")
        types.append(data[start:end])
    indices = table(96, 32)
    check(max(indices) < len(types) and len(set(indices)) == len(indices), "class indices")
    return set(types), {types[i] for i in indices}


def archive(path):
    with zipfile.ZipFile(path) as apk:
        names = set(apk.namelist())
        check(len(names) == len(apk.infolist()), "duplicate ZIP entry")
        check(all(not n.startswith(("/", "lib/")) and ".." not in n.split("/") for n in names),
              "unexpected native library or path")
        check({n for n in names if n.endswith(".dex")} == set(DEX), "DEX inventory")
        check(apk.testzip() is None, "ZIP CRC failure")
        types, declared = set(), set()
        for name in DEX:
            refs, defs = dex_types(apk.read(name))
            check(not (declared & defs), "duplicate DEX definition")
            types.update(refs)
            declared.update(defs)
        payload = {n for n in names if not n.endswith("/") and
                   not re.fullmatch(r"META-INF/(?:MANIFEST\.MF|[^/]+\.(?:RSA|SF|DSA|EC))", n)}
        return types, declared, payload


def resources(text):
    pairs = re.findall(r"^\s*resource (0x7f[0-9a-f]{6}) (\S+)", text, re.M)
    names = dict(pairs)
    check("Package name=com.android.settings id=7f\n" in text and len(names) > 20000 and
          len(names) == len(pairs) == len(set(names.values())), "unexpected resource table")
    return names


def normalize(text, names):
    # Resolve resource IDs before comparing. Preserve all values and manifest attributes.
    text = re.sub(r" \(line=\d+\)$", "", text, flags=re.M)
    return re.sub(r"\b0x7f[0-9a-f]{6}\b", lambda m: names[m[0]], text)


def dump(tool, path):
    def run(*args):
        return subprocess.check_output([tool, "dump", *args, path], encoding="utf-8", timeout=120)

    names = resources(run("resources", "--no-values"))
    trees = [normalize(run("xmltree", "--file", file), names) for file in DOCS]
    return set(names.values()), trees


def original_layout(candidate):
    android = "A: http://schemas.android.com/apk/res/android:"
    settings = "A: http://schemas.android.com/apk/res-auto:"
    key = android + 'key(0x010101e8)='
    rows = ""
    for name in KEYS:
        rows += (f'        E: Preference\n'
                 f'          {android}title(0x010101e1)=@string/{name}\n'
                 f'          {key}"{name}" (Raw: "{name}")\n'
                 f'          {settings}isPreferenceVisible(attr/isPreferenceVisible)=false\n'
                 f'          {settings}searchable(attr/searchable)=false\n')
    check(candidate.count(rows) == 1, "unexpected Owner preference attributes")
    keys = re.findall(re.escape(key) + r'"([^"]+)"', candidate)
    check(all(keys.count(k) == 1 for k in ("permission_settings", *KEYS)), "missing or duplicate row")
    start = keys.index("permission_settings") + 1
    check(tuple(keys[start:start + len(KEYS)]) == KEYS, "unexpected permission row order")
    return candidate.replace(rows, "")


GUIDANCE = {"string/tiro_owner_contact_accounts", "string/tiro_owner_review_selection"}


def compare_tables(old, new, *, previous_owner=False):
    before, (manifest, app, usage, nubia) = old
    after, (manifest2, app2, usage2, nubia2) = new
    expected = {"string/" + node.attrib["name"]
                for node in ET.parse(HERE / "tiro_owner_privacy.xml").getroot()}
    check(len(expected) == 17 and GUIDANCE <= expected, "unexpected Owner strings")
    if previous_owner:
        check(expected - GUIDANCE <= before and before.isdisjoint(GUIDANCE)
              and old[1] == new[1], "expected previous Owner build and identical layouts")
        expected = GUIDANCE
    check(before.isdisjoint(expected) and after == before | expected,
          "unexpected resource names")
    check(all(item in manifest for item in ('package="com.android.settings"',
          'sharedUserId(0x0101000b)="android.uid.system"', 'versionCode(0x0101021b)=36\n',
          'versionName(0x0101021c)="16"')), "wrong Settings build")
    check(manifest == manifest2, "manifest changed")
    check(usage == usage2 and '"tiro_vpn_settings"' in usage, "network controls changed")
    check(nubia == nubia2 and '"tiro_nubia_fan"' in nubia and '"tiro_nubia_triggers"' in nubia,
          "Nubia controls changed")
    base = original_layout(app2)
    if not previous_owner:
        check(app == base, "unrelated App info changes")


def compare_archives(old, new, *, previous_owner=False):
    refs, declared, payload = old
    refs2, declared2, payload2 = new
    check(payload == payload2, "APK file inventory changed")
    if previous_owner:
        check(ADDITIONS <= declared and declared == declared2 and refs == refs2,
              "expected same Owner definitions and DEX types")
    else:
        check(declared.isdisjoint(ADDITIONS) and declared2 == declared | ADDITIONS,
              "unexpected DEX class additions or losses")
    # Strip array dimensions so a new array of a local class isn't an external type.
    external = {t.lstrip(b"[") for t in refs} - declared
    external2 = {t.lstrip(b"[") for t in refs2} - declared2
    check(external == external2, "external DEX type set changed")
    check(APP_CONTEXT in external and APP_SCHEMA not in refs | refs2,
          "unexpected AppFunctions linkage")
    print("DEX class counts", len(declared), len(declared2))
    print("Both APKs reference AppFunctionContext externally and omit AppFunctionSchemaDefinition")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--tools", type=Path, required=True, help="matching Lineage host bin directory")
    parser.add_argument("--previous-owner", action="store_true",
                        help="require the same build with the previous 15 Owner strings")
    args = parser.parse_args()
    for apk in (args.previous, args.candidate):
        subprocess.run([args.tools / "zipalign", "-c", "4", apk], check=True, timeout=60)
        print("APK SHA-256", hashlib.sha256(apk.read_bytes()).hexdigest(), flush=True)
    compare_archives(archive(args.previous), archive(args.candidate), previous_owner=args.previous_owner)
    compare_tables(dump(args.tools / "aapt2", args.previous), dump(args.tools / "aapt2", args.candidate),
                   previous_owner=args.previous_owner)
    delta = "2 new strings, unchanged rows" if args.previous_owner else "17 new strings, 3 rows"
    print(f"PASS manifest, ZIP inventory, alignment, {delta}, VPN and Nubia layouts")
    print("Use apksigner separately for signed builds. Runtime behavior requires a device.")


if __name__ == "__main__":
    main()
