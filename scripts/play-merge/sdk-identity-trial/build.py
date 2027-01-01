"""Compile and check two unsigned release APKs without invoking any device tool."""
import argparse
import hashlib
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
BASE = "org.redmagicworkstation.bindtrial"
PINS = {
    "36/public/android.jar": "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a",
    "tools/linux/bin/aapt2": "0f4474300b737e9bf68fcb3cbb3338c958e51899e3be93c6f429b3aae0ca48df",
    "tools/linux/bin/zipalign": "db322ca007a4ceac0e34688ad896a6ba95166334324c3d8c9db30c4e73d6cf1b",
    "../r8/r8.jar": "c0bd33d6754d3402a6c4a197c44e3d39de0f6545a9c689d420f2c577e6cc7511",
}


def check(ok, message):
    if not ok:
        raise SystemExit(message)


def manifest(client):
    own, peer = ("client", "receiver") if client else ("receiver", "client")
    components = f"""
    <activity android:name="{BASE}.Run" android:exported="true" android:excludeFromRecents="true"/>
    <service android:name="{BASE}.Probe" android:process=":sibling" android:exported="false"/>
    <service android:name="{BASE}.Relay" android:process=":relay" android:isolatedProcess="true"
        android:exported="false"/>""" if client else f"""
    <service android:name="{BASE}.Probe" android:exported="true"/>"""
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{BASE}.{own}" android:versionCode="1">
  <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
  <queries><package android:name="{BASE}.{peer}"/></queries>
  <application android:allowBackup="false">{components}
  </application>
</manifest>
"""


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("--out", type=Path, help="new private directory outside the checkout")
    args = parser.parse_args()
    if args.out:
        check(not args.out.resolve().is_relative_to(HERE.parents[2]), "Choose a private output")
    pre = args.frozen.resolve() / "prebuilts"
    sdk, aapt, align, d8 = [pre / "sdk" / path for path in PINS]
    jdk = pre / "jdk/jdk21/linux-x86/bin"
    for path, digest in PINS.items():
        check(hashlib.sha256((pre / "sdk" / path).read_bytes()).hexdigest() == digest, path)
    helper = (HERE.parent / "sdk-identity/SdkIdentity.java.in").read_bytes()
    check(hashlib.sha256(helper).hexdigest() ==
          "e1ba412affe1c32073049b0a04338a0e3598951394952506b835d38a0e26cb98", "Review helper")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        src = root / "SdkIdentity.java"
        src.write_bytes(helper)
        for kind in ("receiver", "client"):
            client = kind == "client"
            folder = root / kind
            folder.mkdir()
            names = ["Probe"] + (["Run", "Relay"] if client else [])
            classes = folder / "classes"
            xml = folder / "AndroidManifest.xml"
            xml.write_text(manifest(client))
            subprocess.run([jdk / "javac", "--release", "17", "-proc:none", "-cp", sdk,
                            "-d", classes, src, *(HERE / (name + ".java") for name in names)], check=True)
            subprocess.run([jdk / "java", "-Xmx384m", "-cp", d8, "com.android.tools.r8.D8",
                            "--release", "--min-api", "36", "--lib", sdk, "--output", folder,
                            *sorted(classes.rglob("*.class"))], check=True)
            raw = folder / "raw.apk"
            apk = root / (kind + "-unsigned.apk")
            subprocess.run([aapt, "link", "-I", sdk, "--manifest", xml, "-o", raw], check=True)
            with zipfile.ZipFile(raw, "a") as archive:
                archive.write(folder / "classes.dex", "classes.dex")
            subprocess.run([align, "4", raw, apk], check=True)
            subprocess.run([align, "-c", "4", apk], check=True)
            tree = subprocess.check_output([aapt, "dump", "xmltree", apk, "--file",
                                            "AndroidManifest.xml"], text=True)
            check(all(s not in tree for s in ("permission", "debuggable", "testOnly", "sharedUserId",
                                               "intent-filter", "provider", "persistent")), "Manifest flags")
            expected = ["manifest", "uses-sdk", "queries", "package", "application"]
            expected += ["activity", "service", "service"] if client else ["service"]
            check(re.findall(r"^ *E: ([^ ]+)", tree, re.M) == expected
                  and f'package="{BASE}.{kind}"' in tree
                  and re.findall(r":exported\(\w+\)=(\w+)", tree) ==
                  (["true", "false", "false"] if client else ["true"])
                  and re.findall(r":isolatedProcess\(\w+\)=(\w+)", tree) == (["true"] if client else [])
                  and all(any(tag in line and line.endswith("=36") for line in tree.splitlines())
                          for tag in ("minSdkVersion", "targetSdkVersion")), "Manifest shape")
            with zipfile.ZipFile(apk) as archive:
                check(sorted(archive.namelist()) == ["AndroidManifest.xml", "classes.dex", "resources.arsc"],
                      "Unexpected payload")
                dex = archive.read("classes.dex")
                check(b"Lapp/grapheneos/gmscompat/SdkIdentity;" in dex and
                      all(("L" + BASE.replace(".", "/") + "/" + n + ";").encode() in dex
                          for n in names), "Missing classes")
            print(kind, "unsigned release OK")
        if args.out:
            args.out.mkdir(mode=0o700)
            for apk in root.glob("*.apk"):
                shutil.copyfile(apk, args.out / apk.name)


if __name__ == "__main__":
    main()
