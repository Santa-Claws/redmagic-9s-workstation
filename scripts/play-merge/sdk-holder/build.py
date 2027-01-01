"""Authenticate the private config cache and build an unsigned API 36 holder check."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
BASE = "org.redmagicworkstation.holdercheck"
APK = "4a6d49e99c7b72b4d780780da40aec87a992fcba810b1aa30cb1ab64b61e5ee4"
MANIFEST = f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{BASE}" android:versionCode="1">
  <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
  <application android:allowBackup="false">
    <activity android:name="{BASE}.Run" android:exported="true"
        android:excludeFromRecents="true" android:launchMode="singleTask"/>
  </application>
</manifest>
"""


def check(ok, message):
    if not ok:
        raise ValueError(message)


def build(frozen, catalog, cache, output, temp):
    pre = frozen / "prebuilts"
    jdk = pre / "jdk/jdk21/linux-x86/bin"
    pins = runpy.run_path(str(HERE.parent / "sdk-identity-trial/build.py"))["PINS"]
    sdk, aapt, align, r8 = [pre / "sdk" / file for file in pins]
    for path, pin in pins.items():
        check(sha256((pre / "sdk" / path).read_bytes()).hexdigest() == pin, path)
    verify = HERE.parent / "config-candidate/check.py"
    check(sha256(verify.read_bytes()).hexdigest() ==
          "b6263f5236b35b619f77b67f6d68ed1fd707bb803f137a52ec9ee56fe1a896c8", "checker changed")
    opts = dict(cwd=temp, check=True, timeout=90)
    run([sys.executable, "-IB", verify, catalog, cache, pre / "sdk/tools/linux",
         pre / "jdk/jdk25/linux-x86/bin"], **opts)
    # Consume only the copy that passed catalog, publisher, manifest and source verification.
    blob = (temp / "holder.apk").read_bytes()
    check(len(blob) == 24755 and sha256(blob).hexdigest() == APK, "holder changed")
    classes = temp / "classes"
    classes.mkdir()
    run([jdk / "javac", "-proc:none", "--release", "17", "-cp", sdk, "-d", classes,
         HERE / "PinnedHolder.java", HERE / "Run.java"], **opts)
    run([jdk / "java", "-Xmx384m", "-cp", r8, "com.android.tools.r8.D8", "--release",
         "--min-api", "36", "--lib", sdk, "--output", temp, *sorted(classes.rglob("*.class"))],
        **opts)
    dex = (temp / "classes.dex").read_bytes()
    check(all(t in dex for t in (b"getVerifiedSigningInfo", b"getPackageArchiveInfo", APK.encode()))
          and not any(t in dex for t in (b"ClassLoader", b"getDeclaredMethod", b"loadLibrary",
                                         b"startActivity", b"startService", b"Ljava/net/")), "DEX scope")
    (temp / "AndroidManifest.xml").write_text(MANIFEST)
    run([aapt, "link", "-I", sdk, "--manifest", "AndroidManifest.xml", "-o", "raw.apk"], **opts)
    with ZipFile(temp / "raw.apk", "a") as apk:
        apk.writestr(ZipInfo("classes.dex"), dex)
        apk.writestr(ZipInfo("assets/holder.bin"), blob)
    run([align, "4", "raw.apk", "trial.apk"], **opts)
    run([align, "-c", "4", "trial.apk"], **opts)
    tree = run([aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", "trial.apk"],
               capture_output=True, text=True, **opts).stdout
    check(re.findall(r"^ *E: ([^ ]+)", tree, re.M) ==
          ["manifest", "uses-sdk", "application", "activity"]
          and f'package="{BASE}"' in tree and f'"{BASE}.Run"' in tree
          and re.findall(r":exported\(\w+\)=(\w+)", tree) == ["true"]
          and re.findall(r":allowBackup\(\w+\)=(\w+)", tree) == ["false"]
          and not any(x in tree for x in ("permission", "debuggable", "sharedUserId", "persistent")),
          "manifest changed")
    with ZipFile(temp / "trial.apk") as z:
        check(sorted(z.namelist()) ==
              ["AndroidManifest.xml", "assets/holder.bin", "classes.dex", "resources.arsc"]
              and z.read("assets/holder.bin") == blob and z.read("classes.dex") == dex,
              "unexpected outer payload")
    data = (temp / "trial.apk").read_bytes()
    with output.open("xb") as f:
        f.write(data)
    print("Unsigned permission-free trial", sha256(data).hexdigest())


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("frozen", "catalog", "cache", "out"):
        parser.add_argument(arg, type=Path)
    f, c, k, out = vars(parser.parse_args()).values()
    check(not out.is_symlink() and not out.exists()
          and not out.resolve().is_relative_to(HERE.parents[2]), "use a fresh private APK path")
    with TemporaryDirectory() as tmp:
        build(f.resolve(strict=True), c.absolute(), k.absolute(), out.resolve(), Path(tmp))
