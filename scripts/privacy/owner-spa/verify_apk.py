"""Compare the Android 16 SPA update to the previously reviewed Owner summary APK."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
from runpy import run_path
from subprocess import run
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
root = HERE.parent / "owner-update"
prev = run_path(str(root / "verify_apk.py"))
inventory = run_path(str(root / "methods.py"))["inventory"]
check = prev["check"]
BASELINE = "c7e667e48858a771782755b307027bea550e0cf2bf8389a14c86021046bad119"
PIN = {
    "classes.dex": "efed7822ad1fa4167e09182feef8da140f72f609096d77de036fc4c66122589f",
    "classes2.dex": "dcedd8d891811df539d80985dc44bdafd9214c53e0ba8cb0ae3c9d1ad9b15395",
    "classes3.dex": "96be6fc8e2d281d9f60b0a1a2ebba0a277b2efb6661a1e15165ef23f1ab24f36",
}
BASE = b"Lcom/android/settings/"
INFO = BASE + b"spa/app/appinfo/AppInfoSettings"
STORAGE = BASE + b"spa/app/appinfo/AppStoragePreferenceKt"
POLICY = BASE + b"applications/appinfo/OwnerPrivacy"


def verify(old, new, tools, dex):
    check(sha256(old.read_bytes()).hexdigest() == BASELINE, "unexpected comparison APK")
    for apk in old, new:
        run([tools / "zipalign", "-c", "-p", "4", apk], check=True, timeout=60)
    a, b = (prev["owner"]["archive"](apk) for apk in (old, new))
    check(a[2] == b[2], "inventory changed")
    added = b[1] - a[1]
    check(b[0] == a[0] | added and b[1] == a[1] | added and len(added) == 18 and
          all(name.startswith((INFO + b"Kt$", POLICY + b"$", POLICY + b"-")) for name in added),
          "review DEX classes")
    with ZipFile(old) as approved, ZipFile(new) as candidate:
        check(candidate.testzip() is None, "corrupt APK")
        for entry in a[2]:
            data = candidate.read(entry)
            if entry in PIN:
                check(sha256(data).hexdigest() == PIN[entry], "review changed " + entry)
            else:
                check(data == approved.read(entry), "unexpected payload difference " + entry)
    print("PASS identical manifest, resources, assets and all non-DEX payloads", flush=True)
    ids = prev["table"](tools / "aapt2", old)[0]
    c, m, _ = inventory(dex, old, ids)
    d, n, calls = inventory(dex, new, ids, m)
    check(set(c) == a[1] and set(d) == b[1], "incomplete disassembly")
    fields = {key for key in c if c[key] != d[key]}
    check(fields == {BASE + b"R$string;", POLICY + b";"} |
          {STORAGE + b"$$ExternalSyntheticLambda%d;" % i for i in range(3)}, "field metadata")
    changed = {key for key in m.keys() & n.keys() if m[key] != n[key]}
    plus, minus = n.keys() - m.keys(), m.keys() - n.keys()
    check((len(m), len(n), len(plus), len(minus), len(changed)) ==
          (151039, 151112, 87, 14, 16), "method counts")
    targets = plus | minus | changed
    extra = {k for k in targets if not k.startswith((INFO, STORAGE, POLICY))}
    check(extra <= plus and len(extra) == 6 and all(re.match(
        rb"Landroidx/compose/runtime/(?:Composer(?:Impl)?;\.joinKey|ComposerKt;\.(?:access\$)?getKey"
        rb"|JoinedKey;\.get(?:Left|Right)):", k) for k in extra), "unexpected Compose changes")
    check(calls == Counter({b"checkOpNoThrow": 1}), "review network or AppOps calls")
    print("PASS 18 added classes, 87 added methods, 14 removed, 16 changed")
    print("Compare platform signer to the installed app separately.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("previous", type=Path)
    cli.add_argument("candidate", type=Path)
    cli.add_argument("--tools", type=Path, required=True)
    cli.add_argument("--dexdump", type=Path, required=True)
    args = cli.parse_args()
    verify(args.previous, args.candidate, args.tools, args.dexdump)
