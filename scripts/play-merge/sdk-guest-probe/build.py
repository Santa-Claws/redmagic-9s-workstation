"""Build offline launch controls with one disposable, temporary signing key."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
BASE = "org.redmagicworkstation.providertrial"
PINS = {
    "36/public/android.jar": "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a",
    "tools/linux/bin/aapt2": "0f4474300b737e9bf68fcb3cbb3338c958e51899e3be93c6f429b3aae0ca48df",
    "tools/linux/bin/zipalign": "db322ca007a4ceac0e34688ad896a6ba95166334324c3d8c9db30c4e73d6cf1b",
    "../r8/r8.jar": "c0bd33d6754d3402a6c4a197c44e3d39de0f6545a9c689d420f2c577e6cc7511",
    "tools/linux/lib/apksigner.jar": "9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9",
}


def manifest(package, single, version):
    extra = 'android:singleUser="true"' if single else ''
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{package}" android:versionCode="{version}">
  <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
  <application android:allowBackup="false">
    <activity android:name="{BASE}.Probe$Inspect" android:process=":inspect" android:exported="true"
      android:permission="android.permission.DUMP" android:excludeFromRecents="true"/>
    <activity android:name="{BASE}.Probe" android:exported="true"
      android:permission="android.permission.DUMP" android:excludeFromRecents="true"/>
    <provider android:name="{BASE}.Probe$Router" android:authorities="{package}.router"
      android:exported="false" {extra}/>
  </application>
</manifest>"""


def run(*args):
    return subprocess.check_output(args, text=True)


def main():
    os.umask(0o077)
    frozen, out = map(Path, sys.argv[1:])
    if out.resolve().is_relative_to(HERE.parents[2]):
        sys.exit("Use a fresh private directory outside the checkout")
    pre = frozen.resolve() / "prebuilts"
    jdk = pre / "jdk/jdk21/linux-x86/bin"
    tools = [pre / "sdk" / name for name in PINS]
    for item, digest in zip(tools, PINS.values()):
        if hashlib.sha256(item.read_bytes()).hexdigest() != digest:
            sys.exit("Unexpected build input")
    sdk, aapt, align, d8, signer = tools
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=out) as folder:
        root = Path(folder)
        classes = root / "classes"
        java = jdk / "java"
        run(jdk / "javac", "--release", "17", "-proc:none", "-cp", sdk, "-d", classes, HERE / "Probe.java")
        run(java, "-Xmx384m", "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
            "--lib", sdk, "--output", root, *sorted(classes.rglob("*.class")))
        key = root / "once.p12"
        run(jdk / "keytool", "-genkeypair", "-keystore", key, "-storepass", "disposable",
            "-alias", "trial", "-keyalg", "RSA", "-keysize", "3072", "-validity", "7",
            "-dname", "CN=Offline Synthetic Trial")
        builds = [("local", "local", False, 1), ("single", "single", True, 1)]
        builds.extend(("swap" + str(i), "swap", i % 2 == 0, i) for i in range(1, 4))
        for name, suffix, single, version in builds:
            package = BASE + "." + suffix
            xml = root / "AndroidManifest.xml"
            xml.write_text(manifest(package, single, version))
            raw = root / (name + "-raw.apk")
            aligned = root / (name + "-aligned.apk")
            apk = out / ("provider-" + name + ".apk")
            run(aapt, "link", "-I", sdk, "--manifest", xml, "-o", raw)
            with zipfile.ZipFile(raw, "a") as archive:
                archive.write(root / "classes.dex", "classes.dex")
            run(align, "4", raw, aligned)
            run(java, "-jar", signer, "sign", "--ks", key, "--ks-pass", "pass:disposable",
                "--v4-signing-enabled", "false", "--out", apk, aligned)
            run(java, "-jar", signer, "verify", apk)
            run(align, "-c", "4", apk)
            tree = run(aapt, "dump", "xmltree", apk, "--file", "AndroidManifest.xml")
            if (re.findall(r"^ *E: ([^ ]+)", tree, re.M) !=
                    ["manifest", "uses-sdk", "application", "activity", "activity", "provider"]
                    or re.findall(r":exported\(\w+\)=(\w+)", tree) != ["true", "true", "false"]
                    or re.findall(r":singleUser\(\w+\)=(\w+)", tree) != (["true"] if single else [])
                    or re.findall(r":versionCode\(\w+\)=(\w+)", tree) != [str(version)]
                    or tree.count('="android.permission.DUMP"') != 2
                    or f'package="{package}"' not in tree
                    or any(key in tree for key in ("debuggable", "testOnly", "sharedUserId"))):
                sys.exit("Unexpected manifest")
            with zipfile.ZipFile(apk) as archive:
                if archive.read("classes.dex") != (root / "classes.dex").read_bytes():
                    sys.exit("Unexpected bytecode")
            print(name, "signed and checked")


if __name__ == "__main__":
    main()
