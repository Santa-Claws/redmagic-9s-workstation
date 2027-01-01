"""Compare a staged Settings APK with the reviewed access-dialog candidate."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import re
from runpy import run_path
from subprocess import Popen, PIPE, run
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
base = run_path(str(HERE.parent / "owner-access/verify_apk.py"))
wrap, owner, check = base["wrap"], base["owner"], base["check"]
HINT = "string/tiro_owner_saved_access"


def expected_strings():
    strings = wrap["expected_strings"]()
    for file, names in [
        (HERE.parent / "owner-access/tiro_owner_access.xml",
         {"string/tiro_owner_access_" + n for n in ("title", "review", "message")}),
        (HERE / "tiro_owner_summary.xml", {HINT}),
    ]:
        for row in ET.parse(file).getroot():
            key = "string/" + row.attrib["name"]
            check(key in names and row.tag == "string" and len(row) == 0 and key not in strings,
                  "unexpected owner string")
            strings[key] = row.text.replace(r"\n", "\n")
            names.remove(key)
        check(not names, "missing owner string")
    return strings


def check_method(dexdump, candidate):
    # Stream disassembly. Retain only the controller's updateState body.
    marker = b"] com.android.settings.applications.appinfo.AppStoragePreferenceController.updateState:"
    body, reading, count = [], False, 0
    with Popen([dexdump, "-d", "-n", candidate], stdout=PIPE) as process:
        for line in process.stdout:
            if marker in line:
                reading = True
                count += 1
            elif reading and line.lstrip().startswith(b"catches "):
                reading = False
            elif reading:
                body.append(line)
        check(process.wait(timeout=30) == 0, "disassembly failed")
    code = b"".join(body)
    check(count == 1 and not reading and b'"com.instagram.android"' in code and
          b"R$string;.tiro_owner_saved_access:I" in code, "missing compiled summary")
    calls = re.findall(rb"invoke-\S+ .*?}, L[^;]+;\.(\w+):", code)
    check(len(calls) == code.count(b"invoke-") and calls == [
        b"isAppInstalled", b"setSummary", b"getStorageSummary", b"equals", b"myUserId",
        b"isInstantApp", b"getString", b"setSummary"], "review changed summary method calls")
    print("PASS compiled storage hint and method calls")


def compare(previous, candidate, tools, dexdump=None):
    for file in previous, candidate:
        run([tools / "zipalign", "-c", "-p", "4", file], check=True, timeout=60)
        print("APK SHA-256", sha256(file.read_bytes()).hexdigest(), flush=True)
    original = owner["archive"](previous)
    check((wrap["NAMES"] | base["ADDED"]) <= original[1], "expected access-dialog baseline")
    check(owner["archive"](candidate) == original, "unexpected DEX type, definition or ZIP change")
    if dexdump:
        check_method(dexdump, candidate)
    tool = tools / "aapt2"
    names, layouts = owner["dump"](tool, previous)
    check(HINT not in names and owner["dump"](tool, candidate) == (names | {HINT}, layouts),
          "unexpected resource inventory, manifest or layout")
    strings = expected_strings()
    base["review"]["check_strings"](tool, candidate, strings)
    print("PASS", len(strings), "strings, resource names, manifest, selected layouts, DEX inventory")
    print("Verify package signatures, rollback and behavior separately.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("previous", type=Path, help="verified access-dialog package")
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--tools", type=Path, required=True)
    cli.add_argument("--dexdump", type=Path, help="also inspect the compiled updateState method")
    x = cli.parse_args()
    compare(x.previous, x.candidate, x.tools, x.dexdump)
