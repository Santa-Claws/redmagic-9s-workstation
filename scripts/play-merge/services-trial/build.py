"""Build a synthetic SDK 36 two-service lifetime pair. No device access."""
from argparse import ArgumentParser
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
import shutil
from subprocess import DEVNULL, PIPE, run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE / "sdk-foundation"))
import trial
import peer
from dictionary import check, require, PKG

CLIENT = "org.redmagicworkstation.servicepair.client"
SERVER = "org.redmagicworkstation.servicepair.receiver"
RIGHT = SERVER + ".START_TRIAL"


def manifest(client, known):
    own, other = (CLIENT, SERVER) if client else (SERVER, CLIENT)
    if client:
        right = f'<uses-permission android:name="{RIGHT}"/>'
        component = ('<activity android:name=".Run" android:exported="true" android:noHistory="true"'
                     ' android:permission="android.permission.DUMP" android:excludeFromRecents="true"/>')
    else:
        check(re.fullmatch("[0-9A-F]{64}", known), "known signer")
        right = (f'<permission android:name="{RIGHT}" android:knownCerts="{known}"'
                 ' android:protectionLevel="signature|knownSigner"/>')
        component = ('<activity android:name=".Prime" android:exported="true" android:noHistory="true"'
                     ' android:permission="android.permission.DUMP" android:excludeFromRecents="true"/>'
                     f'<service android:name=".Start" android:exported="true" android:permission="{RIGHT}"/>'
                     '<service android:name=".Lookup" android:exported="true"/>')
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{own}"
        android:versionCode="1" android:versionName="1">
        <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
        {right}
        <queries><package android:name="{other}"/></queries>
        <application android:allowBackup="false" android:usesCleartextTraffic="false"
                android:label="Service pair trial">{component}</application>
    </manifest>"""


def tree_digest(tree, client, known):
    """AAPT2 is pinned. Normalize only the disposable signer's two values."""
    if not client:
        if (not re.fullmatch("[0-9A-F]{64}", known) or tree.count(known) != 2
                or f'knownCerts(0x0101062a)="{known}" (Raw: "{known}")' not in tree):
            return None
        tree = tree.replace(known, "<known client>")
    return sha256(tree.encode()).hexdigest()


def verify_tree(tree, client, known):
    expected = ("6290b805ddaeb859caa3d390570b83112ebfca392c92429ee1ef22ed9a027b9c" if client else
                "3b0931f418cd42d91c27d9f87afeb4621b3bf15b469e06b19c5abd58e29f27de")
    check(tree_digest(tree, client, known) == expected, "signed manifest mismatch")
    changes = [("android.permission.DUMP", "android.permission.INTERNET"),
               ("targetSdkVersion(0x01010270)=36", "targetSdkVersion(0x01010270)=35"),
               ("allowBackup(0x01010280)=false", "allowBackup(0x01010280)=true"),
               ("START_TRIAL", "ANOTHER_PERMISSION")]
    if client:
        changes.append(("E: uses-permission", "E: uses-permission-sdk-23"))
    else:
        changes += [(known, "F" * 64 if known != "F" * 64 else "0" * 64),
                    ("0x08000002", "0x00000000"), (".Start", ".Lookup")]
    for before, after in changes:
        altered = tree.replace(before, after)
        check(altered != tree and tree_digest(altered, client, known) != expected,
              "failed manifest negative control")


def build(frozen, stock, tmp):
    aidl = require(stock / "host/linux-x86/bin/aidl",
                   "2f7c4260143406ab7feb9cf7e27fd6746f512b71250d30e76d271a9f0dcf6324")
    pre = frozen / "prebuilts"
    pins = runpy.run_path(str(require(BASE / "sdk-identity-trial/build.py",
                          "1592aa4899486039b3995246ad281f863f021ad540c75d7194c29db3114c345e")))["PINS"]
    sdk, aapt, align, r8 = [require(pre / "sdk" / name, h) for name, h in pins.items()]
    signer = require(pre / "sdk/tools/linux/lib/apksigner.jar",
                     "9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9")
    java = pre / "jdk/jdk21/linux-x86/bin"
    require(java / "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    require(java / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    vm = [java / "java", "-cp", r8]
    sig = [java / "java", "-jar", signer]
    env = dict(PATH="/usr/bin:/bin", TMPDIR=str(tmp), HOME=str(tmp), LC_ALL="C.UTF-8",
               JAVA_TOOL_OPTIONS="-Xmx384m -XX:ActiveProcessorCount=2")

    def invoke(*cmd):
        return run(cmd, cwd=tmp, stdin=DEVNULL, stdout=PIPE, env=env, check=True, timeout=120).stdout.decode()

    disposable = trial.trial_builder()
    digest = disposable["digest"]
    stage = tmp / "keys"
    stage.mkdir()
    keys = peer.keys(disposable, stage, tmp, True, invoke, sig)
    wire = Path("org/redmagicworkstation/servicepair/wire")
    src = tmp / "src" / wire
    src.mkdir(parents=True)
    generated = tmp / "generated"
    for name in ("IStart", "ILookup"):
        source = src / (name + ".aidl")
        shutil.copyfile(HERE / source.name, source)
        invoke(aidl, "--lang=java", "--min_sdk_version=36", "-I", tmp / "src", "-o", generated, source)
    files = sorted(generated.rglob("*.java"))
    check([f.relative_to(generated) for f in files] == [wire / "ILookup.java", wire / "IStart.java"]
          and all(f.read_text().count("data.enforceNoDataAvail()") == 1 for f in files),
          "unexpected generated services")
    known = digest(keys["client"][1]).upper()
    packages = []
    for label in ("client", "receiver"):
        client = label == "client"
        own, other = (CLIENT, SERVER) if client else (SERVER, CLIENT)
        pins = [digest(keys[k][1]) for k in (["receiver"] if client else ["ancestor", "client"])]
        policy = peer.source(peer.CLIENT if client else PKG, pins, True)
        (tmp / "Peer.java").write_text(policy.replace(peer.CLIENT, CLIENT).replace(PKG, SERVER))
        sources = [HERE / "Run.java"] if client else [HERE / "Start.java", HERE / "Lookup.java", HERE / "Prime.java"]
        sources.extend(files)
        classes = tmp / ("classes-" + label)
        invoke(java / "javac", "--release", "17", "-proc:none", "-sourcepath", "", "-d", classes,
               "-cp", sdk, *sources, "Peer.java")
        output = tmp / (label + ".zip")
        invoke(*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
               "--output", output, *sorted(classes.rglob("*.class")))
        invoke(*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check", "--lib", sdk,
               "--source", output)
        with ZipFile(output) as archive:
            check(archive.namelist() == ["classes.dex"], "DEX inventory")
            dex = archive.read("classes.dex")
        check(all(s.encode() in dex for s in [own, other, *pins, RIGHT, "getSigningCertificateHistory",
                                                  "wire.IStart", "wire.ILookup"])
              and all(t not in dex for t in (b"Ljava/lang/reflect/", b"Ljava/net/", b"ClassLoader",
                    b"Ljava/lang/Runtime;", b"com.google.", b"com.android.vending", b"gmscompat",
                    b"startForeground", b"startService", b"startActivity"))
              and (b"BOTH_DEAD" in dex) == client and (b"START_ACCEPTED" in dex) != client,
              "unexpected trial DEX")
        xml = tmp / "AndroidManifest.xml"
        xml.write_text(manifest(client, known))
        raw, aligned = [tmp / (label + ext) for ext in (".raw", ".aligned")]
        invoke(aapt, "link", "-I", sdk, "--manifest", xml, "-o", raw)
        with ZipFile(raw, "a") as archive:
            archive.writestr(ZipInfo("classes.dex"), dex)
        invoke(align, "4", raw, aligned)
        for foreign in (False, True):
            stem = ("foreign" if foreign else "") + label
            apk = tmp / (stem + ".apk")
            rotate = client and not foreign
            identity = "foreignpeer" if foreign else "client" if client else "receiver"
            peer.sign(invoke, sig, keys[identity], aligned, apk,
                      stage / "ancestor.history" if rotate else None,
                      keys["ancestor"][1] if rotate else None, digest, True)
            invoke(align, "-c", "4", apk)
            tree = invoke(aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", apk)
            verify_tree(tree, client, known)
            with ZipFile(apk) as archive:
                check(sorted(archive.namelist()) == ["AndroidManifest.xml", "classes.dex", "resources.arsc"]
                      and archive.read("classes.dex") == dex, "unexpected signed payload")
            packages.append(apk)
    print("PASS SDK 36 and D8 references, two DEX files, four scoped manifests and disposable signatures.")
    return packages, digest


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "output"):
        cli.add_argument(name, type=Path)
    *inputs, output = vars(cli.parse_args()).values()
    inputs = [p.resolve(strict=True) for p in inputs]
    parent = output.parent.resolve(strict=True)
    check(parent.stat().st_uid == os.getuid() and not parent.stat().st_mode & 0o077
          and not any(parent.is_relative_to(p) for p in [*inputs, HERE.parents[2]])
          and output.name not in ("", ".", "..") and not output.exists() and not output.is_symlink(),
          "use a fresh output under private external scratch")
    with TemporaryDirectory(dir=parent) as root:
        apks, digest = build(*inputs, Path(root))
        output.mkdir(mode=0o700)
        for apk in apks:
            shutil.copyfile(apk, output / apk.name)
        (output / "SHA256SUMS").write_text("".join(f"{digest(p)}  {p.name}\n" for p in apks))
        for item in output.iterdir():
            item.chmod(0o600)


if __name__ == "__main__":
    main()
