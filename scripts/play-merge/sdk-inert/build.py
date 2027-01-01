"""Assemble and inspect the disabled SDK 36 core. No signing, installation or app execution."""
import argparse
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
PACKAGE = "org.example.inertcore"
CODE = "app.grapheneos.gmscompat"
ASSET = "assets/gmscompat_config"
MANIFEST = "AndroidManifest.xml"
DEX = "classes.dex"
FINAL = "a289c7ef5848b71a8fd84bf79076468e5ab823eba1c07db35025e3c65b0b284f"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def pinned(p, expected):
    check(p.resolve(strict=True) == p and p.is_file() and digest(p.read_bytes()) == expected,
          "unexpected input " + p.name)
    return p


def check_manifest(tree):
    check(re.findall(rb"^ *E: (\S+)", tree, re.M) ==
          [b"manifest", b"uses-sdk", b"application"], "manifest elements")
    flags = re.findall(rb":(\w+)\(0x\w+\)=(\w+)$", tree, re.M)
    check(flags == [(b"compileSdkVersion", b"36"), (b"minSdkVersion", b"36"),
                    (b"targetSdkVersion", b"36"), (b"hasCode", b"true"),
                    (b"enabled", b"false"), (b"allowBackup", b"false")], "manifest flags")
    check(re.findall(rb':name\(0x\w+\)="([^"]+)"', tree) ==
          [(CODE + ".App").encode()], "component names")
    # Includes package and every compiler-added attribute.
    check(digest(tree) == "53b040341a4ba68d7430b16c9c7029b386a0d43b6680d161a6b641b56c994b0b",
          "unexpected manifest")


def check_components(dump):
    blocks = re.split(rb"^Class #\d+ +-\n", dump, flags=re.M)[1:]
    defs = {}
    for block in blocks:
        match = re.match(rb"  Class descriptor +: 'L([^']+);'\n  Access flags +: 0x(\w+) .*\n"
                         rb"  Superclass +: 'L([^']+);'", block)
        check(match and match[1] not in defs, "invalid class inventory")
        defs[match[1]] = int(match[2], 16), match[3], block
    check(len(defs) == 234, "unexpected class count")
    app = (CODE.replace(".", "/") + "/App").encode()
    check(app in defs and defs[app][:2] == (1, b"android/app/Application"), "application hierarchy")
    check(re.search(rb"name +: '<init>'\n +type +: '\(\)V'\n +access +: 0x10001 "
                    rb"\(PUBLIC CONSTRUCTOR\)\n +code +-", defs[app][2]), "missing public constructor")


def entries(data):
    with ZipFile(BytesIO(data)) as z:
        check(len(z.namelist()) == len(set(z.namelist())) and not z.comment, "archive structure")
        return {name: z.read(name) for name in z.namelist()}


def package(data, expected):
    check(entries(data) == expected, "unexpected payload")
    check(digest(data) == FINAL, "whole APK pin")


def assemble(frozen, stock, core, work):
    host = stock / "host/linux-x86/bin"
    sdk = pinned(frozen / "prebuilts/sdk/36/public/android.jar",
                 "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    aapt = pinned(host / "aapt2", "b1780a9109c450912a75cd3b6ff7e8eac9cb02533bd771f0bdc43762c38e9811")
    align = pinned(host / "zipalign", "5bd0a7ac65cb4901058d9aaa49e88b905010338964c4e2ae00afdb39e5d8f2f8")
    dump = pinned(frozen / "prebuilts/sdk/tools/linux/bin/dexdump",
                  "cccd6b7473b8715672879672838a8e4cf1dfa8a0f008f432c7deb5c79cdce19d")

    def run(*args):
        return subprocess.run(args, cwd=work, check=True, timeout=30, stdout=-1,
                              env=dict(PATH="/usr/bin:/bin", LC_ALL="C", TMPDIR=str(work))).stdout

    def stage(src, name, pin):
        check(src.resolve(strict=True) == src and src.is_file(), "expected regular input")
        data = src.read_bytes()
        check(digest(data) == pin, "unexpected " + name)
        (work / name).write_bytes(data)

    stage(HERE / MANIFEST, MANIFEST, "70f47997109472353469bb20ca201726d60c552004199a75e83edd1f6442502f")
    stage(core / "minimal/compiled.zip", "compiled.zip",
          "b708f58b51b4e0ff2a48b6b0ec88643561c0b394dd563ffb6afc93db8c8495b6")
    stage(core / "minimal/resources.apk", "original.apk",
          "d42a5145c529d12e7c340d1a8146b910dbe022beb270da446da513847c06843d")
    stage(core / "closure/merged.zip", "merged.zip",
          "0f4f5b467bb6e895004ef8e59022139acf426bd293efcb245e9cd01fad24dee1")
    original = entries((work / "original.apk").read_bytes())
    (work / "assets").mkdir()
    (work / ASSET).write_bytes(original[ASSET])
    run(aapt, "link", "-A", "assets", "-I", sdk, "--java", "gen", "--custom-package", CODE,
        "--manifest", MANIFEST, "-o", "linked.apk", "compiled.zip")
    pinned(work / "gen/app/grapheneos/gmscompat/R.java",
           "87bed4b9bf284ec351d8f16fe17aceaa76c57cf2318423682bf115bba68afbb8")
    expected = entries((work / "linked.apk").read_bytes())
    check(expected.keys() == original.keys() and all(expected[k] == original[k]
          for k in original.keys() - {MANIFEST, "resources.arsc"}), "resource drift")
    code = entries((work / "merged.zip").read_bytes())
    check(code.keys() == {DEX}, "expected single DEX")
    expected.update(code)
    with ZipFile(work / "unaligned.apk", "x") as out:
        for name, blob in sorted(expected.items()):
            info = ZipInfo(name)
            info.external_attr = 0o100644 << 16
            out.writestr(info, blob)
    apk = "core.apk"
    run(align, "4", "unaligned.apk", apk)
    run(align, "-c", "4", apk)
    data = (work / apk).read_bytes()
    package(data, expected)
    tree = run(aapt, "dump", "xmltree", apk, "--file", MANIFEST)
    check_manifest(tree)
    check(run(aapt, "dump", "permissions", apk) == f"package: {PACKAGE}\n".encode(), "permissions")
    old = run(aapt, "dump", "resources", "original.apk")
    check(run(aapt, "dump", "resources", apk) == old.replace(
        b"Package name=" + CODE.encode(), b"Package name=" + PACKAGE.encode()), "resource table")
    classes = run(dump, apk)
    check_components(classes)
    return data, tree, classes, expected


def controls(data, tree, classes, expected):
    count = 0

    def reject(fn, sample, reason):
        nonlocal count
        try:
            fn(sample)
        except ValueError as error:
            check(str(error) == reason, "wrong rejection reason")
            count += 1
        else:
            raise ValueError("accepted negative control: " + reason)

    # Mutate inspector output in memory only. Never build an enabled app.
    for tag in ("uses-permission", "permission", "provider", "service", "receiver", "activity",
                "instrumentation", "intent-filter", "queries", "meta-data"):
        reject(check_manifest, tree + f"          E: {tag} (line=5)\n".encode(), "manifest elements")
    for attr in ("enabled", "allowBackup", "hasCode"):
        before = re.search(attr.encode() + rb"\(0x\w+\)=(true|false)", tree)
        flipped = b"false" if before[1] == b"true" else b"true"
        reject(check_manifest, tree[:before.start(1)] + flipped + tree[before.end(1):], "manifest flags")
    reject(check_manifest, tree.replace(PACKAGE.encode(), CODE.encode()), "unexpected manifest")
    reject(check_manifest, tree.replace(b".App\"", b".Other\""), "component names")
    reject(check_components, classes.replace(b"Landroid/app/Application;", b"Landroid/app/Service;"),
           "application hierarchy")
    reject(check_components, classes.replace(b"'<init>'", b"'<other>'"), "missing public constructor")
    reject(check_components, classes.replace(b"/gmscompat/App;", b"/gmscompat/Other;"),
           "application hierarchy")

    def verify(blob):
        package(blob, expected)

    reject(verify, data + b"extra", "whole APK pin")
    for key in (DEX, MANIFEST, ASSET, "resources.arsc", "classes2.dex", "META-INF/OTHER.SF"):
        buf = BytesIO()
        with ZipFile(buf, "w") as z:
            for name, blob in sorted((expected | {key: b"changed"}).items()):
                z.writestr(ZipInfo(name), blob)
        reject(verify, buf.getvalue(), "unexpected payload")
    print(count, "negative controls rejected")


def main():
    os.umask(0o077)
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ("frozen", "stock", "core", "output"):
        ap.add_argument(key, type=Path)
    args = ap.parse_args()
    dest = args.output
    parent = dest.parent
    check(dest.is_absolute() and dest.resolve() == dest and not dest.exists()
          and parent.stat().st_uid == os.getuid() and not parent.stat().st_mode & 0o077,
          "need fresh output in private scratch")
    inputs = [p.resolve(strict=True) for p in (args.frozen, args.stock, args.core)]
    check(all(not dest.is_relative_to(p) for p in inputs + [HERE.parents[2]]), "output inside inputs")
    builds = []
    for _ in range(2):
        with TemporaryDirectory(dir=parent) as tmp:
            data, tree, classes, expected = assemble(*inputs, Path(tmp))
            builds.append(data)
    check(builds[0] == builds[1], "non-reproducible packaging")
    controls(data, tree, classes, expected)
    with dest.open("xb") as output:
        os.fchmod(output.fileno(), 0o600)
        output.write(data)
    print("unsigned disabled APK", digest(data))


if __name__ == "__main__":
    main()
