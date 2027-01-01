"""Build disposable packages for the private v179 startup test. Never installs anything."""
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
sys.path.insert(0, str(HERE))
import startup
from dictionary import check, require, PKG, extract, snapshot
from wire import OLD

BASE = HERE.parent
CLIENT = "org.redmagicworkstation.startupclient"
PERMISSION = PKG + ".STARTUP_TRIAL"
FIXTURE = HERE / "fixture"
HOLDER = "org.redmagicworkstation.deliverytrial.holder"


def manifest(name):
    if name == PKG:
        declaration = f'<permission android:name="{PERMISSION}" android:protectionLevel="signature"/>'
        queries = (HOLDER, CLIENT, CLIENT + ".wrong")
        component = f"""<provider android:name="{PKG}.StartupProvider"
              android:authorities="{PKG}.startup" android:exported="true"
              android:grantUriPermissions="false" android:permission="{PERMISSION}"/>"""
    else:
        check(name in (CLIENT, CLIENT + ".wrong"), "unknown fixture")
        declaration = f'<uses-permission android:name="{PERMISSION}"/>'
        queries = (PKG,)
        component = f"""<activity android:name="{CLIENT}.Run" android:exported="true"
              android:excludeFromRecents="true" android:noHistory="true"/>"""
    packages = "".join(f'<package android:name="{app}"/>' for app in queries)
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
        package="{name}" android:versionName="1" android:versionCode="1">
        <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
        {declaration}
        <queries>{packages}</queries>
        <application android:label="Startup trial" android:usesCleartextTraffic="false"
                android:allowBackup="false">{component}</application>
    </manifest>"""


def trial_builder():
    return runpy.run_path(str(require(BASE / "sdk-delivery-trial/build.py",
                          "cae5ff5844f72dffe9a1e95f3deb5169219384635173948186a6a9ce64fec5c4")))


def package(frozen, shared, tmp, trial):
    data = shared / "delivery"
    pre = frozen / "prebuilts"
    pins = runpy.run_path(str(require(BASE / "sdk-identity-trial/build.py",
                          "1592aa4899486039b3995246ad281f863f021ad540c75d7194c29db3114c345e")))["PINS"]
    sdk, aapt, align, r8 = [require(pre / "sdk" / name, h) for name, h in pins.items()]
    signer = require(pre / "sdk/tools/linux/lib/apksigner.jar",
                     "9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9")
    java = pre / "jdk/jdk21/linux-x86/bin"
    digest = trial["digest"]
    env = dict(PATH="/usr/bin:/bin", TMPDIR=str(tmp), HOME=str(tmp), LC_ALL="C.UTF-8",
               JAVA_TOOL_OPTIONS="-Xmx384m -XX:ActiveProcessorCount=2")

    def invoke(*cmd):
        return run(cmd, cwd=tmp, stdin=DEVNULL, stdout=PIPE, env=env, check=True, timeout=120).stdout.decode()

    key, cert = trial["disposable"](tmp, "startup")
    check(digest(cert) != digest(data / "a.der"), "holder key reused")
    (tmp / "Snapshot.java").write_text("package " + PKG + ";\n" + snapshot())
    (tmp / "Caps.java").write_text("package " + OLD + ";\n" + extract(data))
    payloads = {}
    for side, extra in (("app", [data / "GmsCompatConfigParser.java", data / "PinnedHolder.java",
                                 "Snapshot.java", FIXTURE / "TrialEndpoint.java", FIXTURE / "StartupProvider.java"]),
                        ("caller", ["Caps.java", FIXTURE / "Verify.java", FIXTURE / "Run.java"])):
        classes = tmp / side
        sources = sorted((shared / side).rglob("*.java"))
        check(len(sources) == 5, "wrong contract count")
        invoke(java / "javac", "--release", "17", "-proc:none", "-sourcepath", "", "-d", classes,
               "-cp", sdk, *sources, *extra)
        vm = [java / "java", "-cp", r8]
        output = tmp / (side + ".zip")
        invoke(*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
               "--output", output, *sorted(classes.rglob("*.class")))
        invoke(*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check", "--lib", sdk,
               "--source", output)
        with ZipFile(output) as archive:
            check(archive.namelist() == ["classes.dex"], "DEX inventory")
            dex = archive.read("classes.dex")
        check(startup.DESCRIPTOR.encode() in dex and not any(
              needle in dex for needle in (b"ClassLoader", b"Ljava/lang/reflect/", b"apksig", b"Ljava/net/",
              b"Ljava/lang/Runtime;", b"/ShellCommand;", b"startService", b"/system/", b"/data/local/",
              b"app.grapheneos.gmscompat.config", (data / "179").read_bytes())), "unexpected trial DEX")
        if side == "app":
            check(HOLDER.encode() in dex and b"Snapshot;" in dex and b"getVerifiedSigningInfo" in dex
                  and b"Landroid/util/Log;" not in dex and startup.V1.encode() not in dex, "wrong receiver")
        else:
            check(startup.V1.encode() in dex and b"STARTUP_TRIAL" in dex and b"/Caps;" in dex
                  and b"getVerifiedSigningInfo" not in dex and HOLDER.encode() not in dex, "wrong client")
        payloads[side] = dex

    results = [data / "trial" / (stem + ".apk") for stem in ("holder", "changed", "foreign", "update")]
    for label, name in (("receiver", PKG), ("client", CLIENT), ("wrong", CLIENT + ".wrong")):
        xml = tmp / "AndroidManifest.xml"
        xml.write_text(manifest(name))
        raw, aligned, apk = [tmp / (label + ext) for ext in (".raw", ".aligned", ".apk")]
        invoke(aapt, "link", "-I", sdk, "--manifest", xml, "-o", raw)
        with ZipFile(raw, "a") as archive:
            archive.writestr(ZipInfo("classes.dex"), payloads["app" if name == PKG else "caller"])
        invoke(align, "4", raw, aligned)
        sig = [java / "java", "-jar", signer]
        invoke(*sig, "sign", "--key", key, "--cert", cert, "--v1-signing-enabled", "false",
               "--v2-signing-enabled", "true", "--v3-signing-enabled", "false",
               "--v4-signing-enabled", "false", "--out", apk, aligned)
        report = invoke(*sig, "verify", "--verbose", "--print-certs", apk)
        check(re.findall(r"Signer #\d+ certificate SHA-256 digest: (\w+)", report) == [digest(cert)]
              and "Verified using v2 scheme (APK Signature Scheme v2): true" in report, "signer check")
        invoke(align, "-c", "4", apk)
        tree = invoke(aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", apk)
        nodes = re.findall(r"^ *E: ([^ ]+)", tree, re.M)
        expected = ["manifest", "uses-sdk"]
        if name == PKG:
            expected += ["permission", "queries", "package", "package", "package", "application", "provider"]
            check(re.search(r"protectionLevel\([^)]*\)=0x0*2\b", tree) and HOLDER in tree, "protection")
        else:
            expected += ["uses-permission", "queries", "package", "application", "activity"]
        check(nodes == expected and f'package="{name}"' in tree and PERMISSION in tree and all(x not in tree
              for x in ("android.permission.", "sharedUserId", "debuggable", "testOnly")), "manifest surface")
        with ZipFile(apk) as archive:
            check(sorted(archive.namelist()) == ["AndroidManifest.xml", "classes.dex", "resources.arsc"]
                  and archive.read("classes.dex") == payloads["app" if name == PKG else "caller"]
                  and sha256(archive.read("resources.arsc")).hexdigest()
                  == "1fa3cb291285348ec1b33c85e7317d989467707f4791c4e5302f2d312d1e18c8",
                  "unexpected payload")
        results.append(apk)
    print("SDK 36 verified, two DEX payloads checked, four synthetic holder variants, three same-signer test apps.")
    return results


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "joint", "host", "catalog", "cache", "output"):
        cli.add_argument(name, type=Path)
    *inputs, output = vars(cli.parse_args()).values()
    inputs = [p.resolve(strict=True) for p in inputs]
    parent = output.parent.resolve(strict=True)
    check(parent.stat().st_uid == os.getuid() and not parent.stat().st_mode & 0o077
          and not any(parent.is_relative_to(p) for p in [*inputs, HERE.parents[2]])
          and output.name not in ("", ".", "..") and not output.exists() and not output.is_symlink(),
          "use a new location under private external scratch")
    trial = trial_builder()
    with TemporaryDirectory(dir=parent) as root:
        tmp = Path(root)
        startup.prepare(*inputs[:3], tmp)
        data = tmp / "delivery"
        data.mkdir()
        trial["build"](*inputs[:2], *inputs[3:], data)
        directory = tmp / "packages"
        directory.mkdir()
        apks = package(inputs[0], tmp, directory, trial)
        output.mkdir(mode=0o700)
        for apk in apks:
            shutil.copyfile(apk, output / apk.name)
        (output / "SHA256SUMS").write_text("".join(f"{trial['digest'](p)}  {p.name}\n" for p in apks))
        for item in output.iterdir():
            item.chmod(0o600)


if __name__ == "__main__":
    main()
