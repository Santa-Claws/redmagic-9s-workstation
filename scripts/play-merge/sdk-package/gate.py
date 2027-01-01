"""Resource-only inspection for the disabled SDK companion. Never sign or merge code."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
from subprocess import run
import os
import re
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "hidden-check")]
from audit import aggregate, check, digest, regular
from deps import resolve

PKG = "app.grapheneos.gmscompat"
ANDROID = "http://schemas.android.com/apk/res/android"
NAME = "{" + ANDROID + "}"
APP_R = PKG.replace(".", "/") + "/R"
CONFIG = "assets/gmscompat_config"
SHELL = (f'<manifest xmlns:android="{ANDROID}" package="{PKG}">'
         '<application android:enabled="false" android:allowBackup="false" '
         'android:hasCode="false" android:label="@string/app_name"/></manifest>\n')
DUMP = "96706e50f29c6177a6c5b9a42fd50fb36ff3cf0c8b428556cbce63419f0f043f"
R_HASH = "6dc1678afed8431e54668c0d299f9eee95cbcbe0a79f3ecd25baed9a49884b75"


def pinned(root, name, expected):
    p = regular(root, name)
    check(digest(p) == expected, "changed " + name)
    return p


def gate(text):
    root = ET.fromstring(text)
    check(root.tag == "manifest" and root.attrib == {"package": PKG}
          and [c.tag for c in root] == ["application"], "unexpected manifest surface")
    app = root[0]
    check(not len(app) and app.attrib == {NAME + k: v for k, v in
          dict(enabled="false", allowBackup="false", hasCode="false", label="@string/app_name").items()},
          "app is not a disabled resource shell")


def check_source(ref):
    src = pinned(ref, "AndroidManifest.xml",
                 "87173da2349e7eab5c2315d92538e8d9cdbb405b9738c4d9f5099d802028dfdd")
    # The donor manifest must be rejected. Never feed it to the linker.
    xml = src.read_text()
    cases = [xml, SHELL.replace("<application", '<uses-permission android:name="android.permission.INTERNET"/><application'),
             SHELL.replace("/></manifest>", '><receiver android:exported="true"/></application></manifest>'),
             SHELL.replace("package=", 'android:sharedUserId="android.uid.system" package=')]
    cases.extend(SHELL.replace(k + '="false"', k + '="true"') for k in ("enabled", "allowBackup", "hasCode"))
    for bad in cases:
        try:
            gate(bad)
        except ValueError:
            continue
        raise ValueError("negative manifest test failed")
    gate(SHELL)
    print("Rejected original and six unsafe manifest variants")


def classes(path):
    with ZipFile(path) as z:
        return {n[:-6] for n in z.namelist() if n.endswith(".class")}


def check_libraries(jars, sdk, gen):
    # Narrow regression witnesses. Do not infer third-party API compatibility.
    metadata, = [p for p in jars if p.name == "SettingsLibMetadata.jar"]
    owner = "com/android/settingslib/metadata/PreferenceSearchIndexablesProvider.class"
    public = classes(sdk)
    with ZipFile(metadata) as z:
        data = z.read(owner)
        for kind in ("Contract", "Provider"):
            name = "android/provider/SearchIndexables" + kind
            check(name.encode() in data and name not in public, "SettingsLib search API witness changed")
    toolbar = gen / "com/android/settingslib/collapsingtoolbar/R.java"
    text = toolbar.read_text()
    for field in ("action_bar", "content_frame"):
        check(re.search(r"public static final int " + field + r"=0x7f[0-9a-f]{6};", text),
              "missing final toolbar resource ID")
    print("Captured SettingsLib search API blocker and verified linked toolbar IDs")


def inventory(dex, pin, sdk, jars, gen):
    # Only the existing build runner supplies this authenticated D8 output.
    check(dex.is_file() and not dex.is_symlink() and digest(dex) == pin, "unexpected D8 input")
    with ZipFile(dex) as z:
        check(z.namelist() == ["classes.dex"] and z.getinfo("classes.dex").file_size <= 8 << 20,
              "expected single small DEX")
        data = z.read("classes.dex")
    check(data.startswith(b"dex\n039\0"), "unexpected DEX version")

    def u4(i):
        return unpack_from("<I", data, i)[0]

    types = []
    for i in range(u4(64)):
        index = u4(u4(68) + 4 * i)
        pos = u4(u4(60) + 4 * index)
        while data[pos] >= 128:
            pos += 1
        types.append(data[pos + 1:data.index(b"\0", pos + 1)].decode("ascii"))
    defined = {types[u4(u4(100) + 32 * i)][1:-1] for i in range(u4(96))}
    check({APP_R, APP_R[:-1] + "App", APP_R[:-1] + "MainActivity",
           APP_R[:-1] + "RpcProvider"} <= defined, "missing expected companion classes")
    refs = {s[1:-1] for t in types if (s := t.lstrip("[")).startswith("L")}
    needed = refs - defined - classes(sdk)
    libs = set().union(*(classes(p) for p in jars if p.name != "R.jar"))
    check(not defined & libs, "unexpected bundled libraries")
    # D8 metadata annotations do not imply use of non-SDK executable methods.
    annotations = {"dalvik/annotation/" + n for n in (
        "EnclosingClass", "EnclosingMethod", "Throws", "InnerClass", "SourceDebugExtension",
        "PermittedSubclasses", "MethodParameters", "AnnotationDefault", "MemberClasses", "Signature")}
    rtypes = set().union(*(classes(p) for p in jars if p.name == "R.jar"))
    for name in needed & rtypes:
        parent, sep, kind = name.partition("$")
        text = (gen / (parent + ".java")).read_text()
        check(not sep or "public static final class " + kind + " {" in text,
              "missing linked resource class")
    external = needed - libs - annotations - rtypes
    print(f"Companion-only DEX, {len(defined)} definitions, {len(needed & libs)} unbundled code "
          f"types, {len(needed & rtypes)} unbundled R types, {len(needed & annotations)} metadata "
          f"types, {len(external)} unresolved")
    return external


def verify(frozen, stock, ref, work, dex=None, pin=None):
    """Paths are absolute. work must be an empty private temporary directory."""
    check(work.resolve(strict=True) == work and not any(work.iterdir())
          and work.stat().st_uid == os.getuid() and not work.stat().st_mode & 0o077,
          "expected empty private scratch")
    check((dex is None) == (pin is None), "DEX and pin must be supplied together")
    sdk = pinned(frozen, "prebuilts/sdk/36/public/android.jar",
                 "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    tool = pinned(stock, "host/linux-x86/bin/aapt2",
                  "b1780a9109c450912a75cd3b6ff7e8eac9cb02533bd771f0bdc43762c38e9811")
    pinned(stock, "soong/module_bp_java_deps.json",
           "dad86d461b3349a9eb569a5d722ac69cad2f3d9cf3047a2e7c5aa3ff708e4718")
    check_source(ref)
    asset = pinned(ref, CONFIG, "e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244")
    pinned(ref, "gen/" + APP_R + ".java", R_HASH)
    resources = sorted(p.relative_to(ref).as_posix() for p in (ref / "res").rglob("*") if p.is_file())
    check(aggregate(ref, resources) == "053104fa410470373df268eca4b1d08220dfd89a32b05723dc51cee36676d878",
          "changed companion resources")
    base = stock / "soong/.intermediates"
    paths = resolve(base)
    check(aggregate(base, [p.relative_to(base).as_posix() for p in paths]) ==
          "ce5c3eb8cb4b7f9742124a6076388e3b1c03e62eb56ea249eb5bf2dcf449fdd2",
          "changed dependency set")
    libs = [p for p in paths if p.name == "package-res.apk"]
    jars = [p for p in paths if p.suffix == ".jar"]

    def aapt(*args):
        return run([tool, *args], cwd=work, check=True, capture_output=True,
                   env={"PATH": "/usr/bin:/bin", "HOME": str(work), "TMPDIR": str(work),
                        "LC_ALL": "C"}).stdout

    tags = Counter()
    for lib in libs:
        xml = aapt("dump", "xmltree", lib, "--file", "AndroidManifest.xml")
        tags.update(re.findall(r"^\s*E: ([\w-]+)", xml.decode(), re.M))
    excluded = {k: v for k, v in tags.items() if k not in {"manifest", "application", "uses-sdk"}}
    print("Library manifest elements excluded", dict(sorted(excluded.items())))
    for n in [*resources, CONFIG]:
        (work / n).parent.mkdir(parents=True, exist_ok=True)
        (work / n).write_bytes((ref / n).read_bytes())
    (work / "AndroidManifest.xml").write_text(SHELL)
    aapt("compile", "--dir", "res", "-o", "resources.zip")
    aapt("link", "-A", "assets", "-I", sdk, "--auto-add-overlay", "--no-static-lib-packages",
         "--java", "gen", "--manifest", "AndroidManifest.xml", "--min-sdk-version", "36",
         "--target-sdk-version", "36", "-o", "resources.apk",
         *(arg for lib in libs for arg in ("-R", lib)), "-R", "resources.zip")
    dump = aapt("dump", "xmltree", "resources.apk", "--file", "AndroidManifest.xml")
    check(sha256(dump).hexdigest() == DUMP, "binary manifest changed")
    with ZipFile(work / "resources.apk") as z:
        names = z.namelist()
        check(len(set(names)) == len(names) and {n for n in names if not n.startswith("res/")} ==
              {"AndroidManifest.xml", "resources.arsc", CONFIG}, "unexpected package payload")
        check(z.read(CONFIG) == asset.read_bytes(), "asset did not survive link")
    gen = work / "gen"
    pinned(gen, APP_R + ".java", R_HASH)
    outputs = [p.relative_to(gen).as_posix() for p in gen.rglob("*.java")]
    check(aggregate(work, ["gen/" + n for n in outputs]) ==
          "4789c800f2cc46466fee7d97e26b46ecc031b362d1f1a930de39c39869a657db",
          "changed linked resource identifiers")
    namespaces = {n for p in jars if p.name == "R.jar" for n in classes(p) if n.endswith("/R")}
    check({n[:-5] for n in outputs} == namespaces | {APP_R}, "resource namespace mismatch")
    print(f"SDK 36 link passed, {len(libs)} resource libraries, {len(outputs)} R sources, "
          "no permissions, components or code")
    check_libraries(jars, sdk, gen)
    if dex is not None:
        return inventory(dex, pin, sdk, jars, gen)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for arg in ("frozen", "stock", "companion"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="sdk-package-") as tmp:
        verify(*(p.resolve(strict=True) for p in vars(args).values()), Path(tmp).resolve())
