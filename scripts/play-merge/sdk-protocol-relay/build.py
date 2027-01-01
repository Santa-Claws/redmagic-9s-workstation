"""Rebuild the unmodified SDK receiver plus a separate three-UID relay experiment."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import runpy
import shutil
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
source = HERE.parent / "sdk-protocol-trial/build.py"
if sha256(source.read_bytes()).hexdigest() != "1c59cb71d579792248059dec22c4677aa13aa5ec1ef1bbd0cd1665fe4a3f1ec4":
    raise ValueError("changed protocol trial")
trial = runpy.run_path(str(source))
BASE = trial["PAIR"]
check, pinned, replace = (trial[n] for n in ("check", "pinned", "replace"))
PINS = {"receiver": trial["PINS"]["receiver"],
        "client": "bc8d7a54dce71fe94325a355790d04700284b7a6a9a5031977cd6a8cef099296",
        "relay": "2f6a494709d917b19dbef705eeac9ad11908df8bf095934e36f7f89b19d59adb"}


def activity():
    s = pinned(HERE.parent, "sdk-identity-trial/Run.java",
               "7d42e9643005ae2283b9d200446b4ff863f7a15e97bdd91d17a5d6edcefbc746").read_text()
    s = s.replace("org.redmagicworkstation.bindtrial", BASE).replace("BINDER_TRIAL", "RELAY_TRIAL")
    s = replace(s, "new IBinder[3]", "new IBinder[2]")
    s = replace(s, BASE + ".RUN", BASE + ".RELAY")
    s = s[:s.index("            if (pm.getPackageUid")] + """            if (!Relay.peers(this)) {
                complete("FAIL_PAIR");
                return;
            }
            connect(0, Relay.THIRD, Relay.class);
            connect(1, Relay.CLIENT, Relay.class);
""" + s[s.index("        } catch (PackageManager.NameNotFoundException"):]
    return s[:s.index("            if (!Probe.ask")] + """            return Relay.exercise(this, peers);
""" + s[s.index("        } catch (RemoteException"):]


def manifest(kind):
    if kind == "client":
        queries = ("receiver", "relay")
        components = f"""<activity android:name="{BASE}.Run" android:exported="true" android:excludeFromRecents="true"/>
        <service android:name="{BASE}.Relay" android:exported="false" android:isolatedProcess="true" android:process=":isolated"/>"""
    else:
        queries = ("receiver", "client")
        components = f'<service android:name="{BASE}.Relay" android:exported="true"/>'
    packages = "".join(f'<package android:name="{BASE}.{p}"/>' for p in queries)
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
      package="{BASE}.{kind}" android:versionCode="1">
      <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
      <queries>{packages}</queries>
      <application android:allowBackup="false">{components}</application>
    </manifest>"""


def build(f, s, work, receiver, out):
    sdk, _, java, javac, r8, d8 = trial["toolchain"](f, s)
    aapt, align = [pinned(f / "prebuilts/sdk", n, h) for n, h in trial["factory"]["PINS"].items()
                   if n.endswith(("aapt2", "zipalign"))]
    wire = work / "startup-app" / trial["PACKAGE"] / "wire"
    ipc = [wire / "IClientOfGmsCore2Gca.java", wire / "fileservice/IFileProxyService.java"]
    vm = ["-Xmx384m", "-XX:ActiveProcessorCount=2", "-XX:-UsePerfData"]
    apks = [pinned(receiver, "receiver-unsigned.apk", PINS["receiver"])]
    for kind in ("client", "relay"):
        stage = work / ("extended-" + kind)
        stage.mkdir()
        opts = dict(cwd=stage, check=True, timeout=90, env=dict(PATH="/usr/bin:/bin", LC_ALL="C.UTF-8",
                    HOME=str(stage), TMPDIR=str(stage)))
        sources = [HERE / "Relay.java", *ipc]
        if kind == "client":
            (stage / "Run.java").write_text(activity())
            sources.append(stage / "Run.java")
        run([javac, *("-J" + v for v in vm), "--release", "17", "-proc:none", "-sourcepath", "",
             "-cp", sdk, "-d", "classes", *sources], **opts)
        run([java, *vm, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
             "--output", "trial.zip", *sorted((stage / "classes").rglob("*.class"))], **opts)
        run([java, *vm, "-cp", r8, "com.android.tools.r8.tracereferences.TraceReferences",
             "--check", "--lib", sdk, "--source", "trial.zip"], **opts)
        (stage / "AndroidManifest.xml").write_text(manifest(kind))
        run([aapt, "link", "-I", sdk, "--manifest", "AndroidManifest.xml", "-o", "raw.apk"], **opts)
        info = run([aapt, "dump", "xmltree", "raw.apk", "--file", "AndroidManifest.xml"],
                   capture_output=True, text=True, **opts).stdout
        check("permission" not in info.lower() and BASE + "." + kind in info and
              ("isolatedProcess" in info) == (kind == "client"), "unexpected manifest")
        with ZipFile(stage / "trial.zip") as z, ZipFile(stage / "raw.apk", "a") as apk:
            check(z.namelist() == ["classes.dex"], "unexpected DEX")
            apk.writestr(ZipInfo("classes.dex"), z.read("classes.dex"))
        apk = stage / (kind + "-unsigned.apk")
        run([align, "4", "raw.apk", apk], **opts)
        run([align, "-c", "4", apk], **opts)
        print(kind, sha256(apk.read_bytes()).hexdigest(), flush=True)
        apks.append(pinned(stage, apk.name, PINS[kind]))
    out.mkdir(mode=0o700)
    for apk in apks:
        shutil.copyfile(apk, out / apk.name)


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "host", "companion", "out"):
        cli.add_argument(name, type=Path)
    f, s, h, c, out = [p.resolve() for p in vars(cli.parse_args()).values()]
    check(not out.exists() and not out.is_relative_to(HERE.parents[2]), "choose fresh private output")
    trial["factory"]["framework"](h / "overlay/tree")
    with TemporaryDirectory() as tmp:
        ref, work, pair = (Path(tmp) / n for n in ("ref", "work", "pair"))
        check(all(":" not in str(p) for p in (f, s, h, c, work)), "classpath separator")
        ref.mkdir()
        work.mkdir()
        runner, protocol = trial["runner"], trial["protocol"]
        runner.observer(f, s, h, c, ref, 7)
        runner.build(f, s, h, ref, work, protocol, 7)
        protocol.validate(f, s, c, work)
        trial["pair"](f, s, work, pair)
        build(f, s, work, pair, out)
