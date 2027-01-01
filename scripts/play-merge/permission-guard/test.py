#!/usr/bin/env python3
"""Offline regression for either the input or output of guard.py."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from guard import HOOKS, INPUT, KEEP, PROMPT, SETTING, STOCK, VERITY, transform
from trim import check, digest, read_tree

OUT = {
    HOOKS: "0d2a904e4fdd1e174937199fb24929133b4e072afcd4bcabca139322f64e897c",
    SETTING: "bf285a067f4d28b3657e9d17d9a576f30164e99239e429d80b437136426381c3",
    PROMPT: "41856ecc03ff496cf3a983379cc636804b6c76eada1d395335609a135e129483",
}


def validate(frozen, before):
    if VERITY in before:
        after = transform(frozen, before)
        check(set(before) - set(after) == {VERITY}, "deletions")
        check({p for p in after if after[p] != before[p]} == set(STOCK) | set(OUT), "writes")
        for path in INPUT:
            try:
                transform(frozen, before | {path: before[path] + b" "})
            except SystemExit as error:
                check(path in str(error), error)
            else:
                check(False, "accepted drift " + path)
        print("Rejected drift in all", len(INPUT), "pinned inputs")
    else:
        after = before
    for path, pin in (STOCK | OUT | {p: INPUT[p] for p in KEEP}).items():
        check(sha256(after[path]).hexdigest() == pin, path)
        if path in STOCK:
            check((frozen / path).read_bytes() == after[path], path)
    check(VERITY not in after and not (frozen / VERITY).exists(), VERITY)
    for path, data in after.items():
        if path.endswith((".java", ".kt")):
            for name in (b"PackageVerityExt", b"NewlyInstalledInUserId", b"syncGosPackageState"):
                check(name not in data, path)
    check(after[PROMPT].count(b"mRequestedPermissions = filterForDialog(") == 2, "prompt merge")
    check(b"requestedPermissionsForViewModel" not in after[PROMPT], "prompt input")
    return after


def fixture(after):
    def method(path, signature, stop="\n    }"):
        src = after[path].decode()
        start = src.index("    " + signature)
        body = src[start:src.index(stop, start)]
        if stop != "\n    }":
            body += "        return true;"
        return body.replace("@NonNull ", "").replace("@UserIdInt ", "") + "\n    }\n"

    methods = {
        "SETTING": method(SETTING, "public PackageSetting setSharedUserAppId(")
                   + method(SETTING, "public void setGosPackageState("),
        "HOOKS": method(HOOKS, "public static GosPackageState getUnfiltered(Computer")
                 + method(HOOKS, "public static GosPackageState getFiltered(Computer")
                 + method(HOOKS, "static boolean set(PackageManagerService", "\n        if ((editorFlags"),
        "PROMPT": method(PROMPT, "private static List<String> filterForDialog("),
        "UTILS": method(KEEP[1], "public static boolean shouldSkipPermissionRequestDialog(")
                 + method(KEEP[1], "public static boolean shouldSpoofPermissionRequestResult(")
                 + method(KEEP[1], "private static int getSpoofablePermissionDflag("),
    }
    source = (HERE / "GuardFixture.java.in").read_text()
    for name, body in methods.items():
        marker = "// INSERT " + name
        check(source.count(marker) == 1, marker)
        source = source.replace(marker, body)
    with TemporaryDirectory() as tmp:
        src = Path(tmp) / "GuardFixture.java"
        src.write_text(source)
        subprocess.run(["javac", "-proc:none", "-d", tmp, str(src)], check=True, cwd=tmp)
        subprocess.run(["java", "-ea", "-cp", tmp, "GuardFixture"], check=True, cwd=tmp)


if __name__ == "__main__":
    check(len(sys.argv) == 3, "test.py FROZEN REVIEW_ROOT")
    files = validate(Path(sys.argv[1]), read_tree(Path(sys.argv[2])))
    fixture(files)
    print("PASS permission guard", digest(files))
