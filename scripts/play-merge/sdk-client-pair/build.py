"""Build a synthetic SDK 36 method-1 discovery pair. No device access."""
from argparse import ArgumentParser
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

CLIENT = "org.redmagicworkstation.clientpair.client"
SERVER = "org.redmagicworkstation.clientpair.receiver"
OLD = "com.android.internal.gmscompat.IClientOfGmsCore2Gca"
NEW = OLD + ".ReducedV1_11935880d96f81f4e6203e64c803a0a9965b2e399a3eb78dd49c0fd3ea746c03"


def manifest(client):
    own, other = (CLIENT, SERVER) if client else (SERVER, CLIENT)
    component = ('<activity android:name=".Run" android:exported="true" android:noHistory="true"'
                 ' android:excludeFromRecents="true"/>' if client else
                 f'<provider android:name=".RpcProvider" android:authorities="{SERVER}.RpcProvider"'
                 ' android:exported="true" android:grantUriPermissions="false"/>')
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{own}"
        android:versionCode="1" android:versionName="1">
        <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
        <queries><package android:name="{other}"/></queries>
        <application android:allowBackup="false" android:usesCleartextTraffic="false"
                android:label="Client pair trial">{component}</application>
    </manifest>"""


def build(frozen, stock, joint, tmp):
    contract = runpy.run_path(str(BASE / "sdk-client-contract/contract.py"))
    _, caller, app = contract["prepare"](frozen, stock, joint, tmp)
    pre = frozen / "prebuilts"
    pins = runpy.run_path(str(require(BASE / "sdk-identity-trial/build.py",
                          "1592aa4899486039b3995246ad281f863f021ad540c75d7194c29db3114c345e")))["PINS"]
    sdk, aapt, align, r8 = [require(pre / "sdk" / name, h) for name, h in pins.items()]
    signer = require(pre / "sdk/tools/linux/lib/apksigner.jar",
                     "9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9")
    java = pre / "jdk/jdk21/linux-x86/bin"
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
    packages = []
    for label in ("client", "receiver", "legacy"):
        client, legacy = label == "client", label == "legacy"
        own, other = (CLIENT, SERVER) if client else (SERVER, CLIENT)
        pins = [digest(keys[k][1]) for k in (["receiver"] if client else ["ancestor", "client"])]
        policy = peer.source(peer.CLIENT if client else PKG, pins, True)
        (tmp / "Peer.java").write_text(policy.replace(peer.CLIENT, CLIENT).replace(PKG, SERVER))
        sources = [HERE / "Run.java"] if client else [
            HERE / "RpcProvider.java", HERE / ("legacy/Endpoint.java" if legacy else "Endpoint.java")]
        if not legacy:
            wire = (caller / "com/android/internal/gmscompat" if client
                    else app / "app/grapheneos/gmscompat/wire")
            sources.extend([wire / "IClientOfGmsCore2Gca.java", wire / "fileservice/IFileProxyService.java"])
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
        check(all(s.encode() in dex for s in [own, other, *pins, "getSigningCertificateHistory"])
              and all(t not in dex for t in (b"Ljava/lang/reflect/", b"Ljava/net/", b"ClassLoader",
                    b"Ljava/lang/Runtime;", b"com.google.", b"com.android.vending", b"IGms2Gca"))
              and (NEW.encode() in dex) == (not legacy)
              and (OLD.encode() + b"\0" in dex) == (client or legacy)
              and (b"noteBinderUse" in dex) == (not legacy)
              and (b"NOTE_ACCEPTED" in dex) == (label == "receiver")
              and (b"UNEXPECTED_LEGACY_METHOD" in dex) == legacy
              and (b"LEGACY_REFUSED" in dex) == client, "unexpected trial DEX")
        xml = tmp / "AndroidManifest.xml"
        xml.write_text(manifest(client))
        raw, aligned = [tmp / (label + ext) for ext in (".raw", ".aligned")]
        invoke(aapt, "link", "-I", sdk, "--manifest", xml, "-o", raw)
        with ZipFile(raw, "a") as archive:
            archive.writestr(ZipInfo("classes.dex"), dex)
        invoke(align, "4", raw, aligned)
        for foreign in ([False] if legacy else [False, True]):
            stem = ("foreign" if foreign else "") + label
            apk = tmp / (stem + ".apk")
            rotate = client and not foreign
            identity = "foreignpeer" if foreign else "client" if client else "receiver"
            peer.sign(invoke, sig, keys[identity], aligned, apk,
                      stage / "ancestor.history" if rotate else None,
                      keys["ancestor"][1] if rotate else None, digest, True)
            invoke(align, "-c", "4", apk)
            tree = invoke(aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", apk)
            nodes = re.findall(r"^ *E: ([^ ]+)", tree, re.M)
            check(nodes == ["manifest", "uses-sdk", "queries", "package", "application",
                            "activity" if client else "provider"]
                  and f'package="{own}"' in tree and f'"{other}"' in tree
                  and not any(t in tree for t in ("android.permission.", "sharedUserId", "debuggable",
                                                  "testOnly", "forceQueryable")), "manifest mismatch")
            with ZipFile(apk) as archive:
                check(sorted(archive.namelist()) == ["AndroidManifest.xml", "classes.dex", "resources.arsc"]
                      and archive.read("classes.dex") == dex, "unexpected signed payload")
            packages.append(apk)
    print("PASS SDK 36 and D8 references, three DEX files, five scoped manifests and disposable signatures.")
    return packages, digest


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "joint", "output"):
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
