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
import peer
from peer import CLIENT
from dictionary import check, require, PKG, extract, snapshot
from wire import OLD

BASE = HERE.parent
PERMISSION = PKG + ".STARTUP_TRIAL"
FIXTURE = HERE / "fixture"
HOLDER = "org.redmagicworkstation.deliverytrial.holder"


def manifest(name, independent, version, cold=False):
    app = f' android:name="{CLIENT}.Cold"' if cold and name != PKG else ""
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
    if independent:
        declaration = ""
        component = component.replace(f' android:permission="{PERMISSION}"', "")
    packages = "".join(f'<package android:name="{app}"/>' for app in queries)
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
        package="{name}" android:versionName="1" android:versionCode="{version}">
        <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
        {declaration}
        <queries>{packages}</queries>
        <application{app} android:label="Startup trial" android:usesCleartextTraffic="false"
                android:allowBackup="false">{component}</application>
    </manifest>"""


def trial_builder():
    return runpy.run_path(str(require(BASE / "sdk-delivery-trial/build.py",
                          "cae5ff5844f72dffe9a1e95f3deb5169219384635173948186a6a9ce64fec5c4")))


def package(frozen, shared, tmp, trial, independent, cold=False):
    check(independent or not cold, "cold client requires independent signers")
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

    sig = [java / "java", "-jar", signer]
    keys = peer.keys(trial, tmp, data, independent, invoke, sig)
    client = [digest(keys["client"][1])]
    if independent:
        client.insert(0, digest(keys["ancestor"][1]))
    receiver = [digest(keys["receiver"][1])]
    (tmp / "Snapshot.java").write_text("package " + PKG + ";\n" + snapshot())
    (tmp / "Caps.java").write_text("package " + OLD + ";\n" + extract(data))
    payloads = {}
    caller = [FIXTURE / "Run.java"]
    if cold:
        caller = [FIXTURE / "cold/Run.java", FIXTURE / "cold/Cold.java",
                  require(BASE / "sdk-startup-link/StartupLink.java",
                          "1593875710b4e56a02600a41f25743f613ca2e5a387ede92fdac5126ea137477")]
    for side, extra in (("app", [data / "GmsCompatConfigParser.java", data / "PinnedHolder.java",
                                 "Snapshot.java", FIXTURE / "TrialEndpoint.java", FIXTURE / "StartupProvider.java"]),
                        ("caller", ["Caps.java", FIXTURE / "Verify.java", *caller])):
        pins = client if side == "app" else receiver
        (tmp / "Peer.java").write_text(peer.source(PKG if side == "app" else CLIENT, pins, independent))
        classes = tmp / side
        sources = sorted((shared / side).rglob("*.java"))
        check(len(sources) == 5, "wrong contract count")
        invoke(java / "javac", "--release", "17", "-proc:none", "-sourcepath", "", "-d", classes,
               "-cp", sdk, *sources, *extra, "Peer.java")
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
        # The decoded dictionary does contain Google flag namespaces. The peer policy must not.
        peer_class = (classes / (PKG if side == "app" else CLIENT).replace(".", "/") / "Peer.class").read_bytes()
        check(all(pin.encode() in dex and pin.encode() in peer_class for pin in pins)
              and not any(token in peer_class for token in (b"com.google.", b"com.android.vending"))
              and b"getSigningCertificateHistory" in dex, "missing peer pins or wrong role")
        if side == "app":
            check(HOLDER.encode() in dex and b"Snapshot;" in dex and b"getVerifiedSigningInfo" in dex
                  and b"Landroid/util/Log;" not in dex and startup.V1.encode() not in dex, "wrong receiver")
        else:
            check((startup.V1.encode() in dex) != cold and b"STARTUP_TRIAL" in dex and b"/Caps;" in dex
                  and all((token in dex) == cold for token in
                          (b"COLD_VERIFIED", b"COLD_REJECTED", b"acquireUnstableContentProviderClient",
                           b"/Cold;", b"/StartupLink;"))
                  and b"getVerifiedSigningInfo" not in dex and HOLDER.encode() not in dex, "wrong client")
        payloads[side] = dex

    results = [data / "trial" / (stem + ".apk") for stem in ("holder", "changed", "foreign", "update")]
    for label, name, identity, version in peer.variants(independent):
        xml = tmp / "AndroidManifest.xml"
        xml.write_text(manifest(name, independent, version, cold))
        raw, aligned, apk = [tmp / (label + ext) for ext in (".raw", ".aligned", ".apk")]
        invoke(aapt, "link", "-I", sdk, "--manifest", xml, "-o", raw)
        with ZipFile(raw, "a") as archive:
            archive.writestr(ZipInfo("classes.dex"), payloads["app" if name == PKG else "caller"])
        invoke(align, "4", raw, aligned)
        if independent and version == 1 and label not in ("receiver", "client", "wrong"):
            base = "receiver" if name == PKG else "client"
            check((tmp / (base + ".aligned")).read_bytes() == aligned.read_bytes(),
                  "peer control must change signing details only")
        history = ancestor = None
        if independent and identity == "client" and label != "nohistory":
            old = "foreignpeer" if label == "otherhistory" else "ancestor"
            history, ancestor = tmp / (old + ".history"), keys[old][1]
        peer.sign(invoke, sig, keys[identity], aligned, apk, history, ancestor, digest, independent)
        invoke(align, "-c", "4", apk)
        tree = invoke(aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", apk)
        nodes = re.findall(r"^ *E: ([^ ]+)", tree, re.M)
        expected = ["manifest", "uses-sdk"]
        if not independent:
            expected += ["permission" if name == PKG else "uses-permission"]
            if name == PKG:
                check(re.search(r"protectionLevel\([^)]*\)=0x0*2\b", tree), "protection")
        if name == PKG:
            expected += ["queries", "package", "package", "package", "application", "provider"]
            check(HOLDER in tree and CLIENT + ".wrong" in tree and f'"{CLIENT}"' in tree, "client visibility")
        else:
            expected += ["queries", "package", "application", "activity"]
        check(nodes == expected and f'package="{name}"' in tree and (PERMISSION in tree) != independent
              and (f'"{CLIENT}.Cold"' in tree) == (cold and name != PKG)
              and re.search(rf"versionCode\([^)]*\)={version}\b", tree)
              and all(x not in tree for x in ("android.permission.", "sharedUserId", "debuggable", "testOnly")),
              "manifest surface")
        with ZipFile(apk) as archive:
            check(sorted(archive.namelist()) == ["AndroidManifest.xml", "classes.dex", "resources.arsc"]
                  and archive.read("classes.dex") == payloads["app" if name == PKG else "caller"]
                  and sha256(archive.read("resources.arsc")).hexdigest()
                  == "1fa3cb291285348ec1b33c85e7317d989467707f4791c4e5302f2d312d1e18c8",
                  "unexpected payload")
        results.append(apk)
    print("SDK 36, two DEX payloads and four synthetic holder variants verified.",
          "Nine independent-key fixtures." if independent else "Three same-key fixtures.")
    return results


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "joint", "host", "catalog", "cache", "output"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--cross-signer", action="store_true", help="rotate client key and test independent signers")
    cli.add_argument("--cold", action="store_true", help="measure independent peers at Application startup")
    *inputs, output, independent, cold = vars(cli.parse_args()).values()
    if cold and not independent:
        cli.error("--cold requires --cross-signer")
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
        apks = package(inputs[0], tmp, directory, trial, independent, cold)
        output.mkdir(mode=0o700)
        for apk in apks:
            shutil.copyfile(apk, output / apk.name)
        (output / "SHA256SUMS").write_text("".join(f"{trial['digest'](p)}  {p.name}\n" for p in apks))
        for item in output.iterdir():
            item.chmod(0o600)


if __name__ == "__main__":
    main()
