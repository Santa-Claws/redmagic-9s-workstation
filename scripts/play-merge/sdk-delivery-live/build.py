"""Private SDK 36 single-process delivery trial. Uses the previously verified holder batch."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
READER = "org.redmagicworkstation.deliverylive.reader"
TRIAL = BASE / "sdk-delivery-trial/build.py"
if sha256(TRIAL.read_bytes()).hexdigest() != "cae5ff5844f72dffe9a1e95f3deb5169219384635173948186a6a9ce64fec5c4":
    raise ValueError("review changed trial")
old = runpy.run_path(str(TRIAL))
pin, digest, require, replace = (old[x] for x in ("pin", "digest", "require", "replace"))
holder = old["SYNTHETIC"]


def build(frozen, stock, host, catalog, cache, batch, expected, tmp):
    def run(*cmd, cwd=tmp):
        result = subprocess.run(cmd, cwd=cwd, timeout=180, stdin=subprocess.DEVNULL,
                                capture_output=True, env=dict(PATH="/usr/bin:/bin", HOME=str(tmp),
                                TMPDIR=str(tmp), LC_ALL="C.UTF-8",
                                JAVA_TOOL_OPTIONS="-Xmx384m -XX:ActiveProcessorCount=2"))
        require(result.returncode == 0, "failed " + Path(cmd[0]).name + " at " + str(sys._getframe(1).f_lineno))
        return result.stdout.decode()

    def signer(apk):
        report = run(*sigcmd, "verify", "--verbose", "--print-certs", apk)
        certs = re.findall(r"Signer #\d+ certificate SHA-256 digest: ([0-9a-f]{64})", report)
        require(len(certs) == 1 and "Verified using v2 scheme (APK Signature Scheme v2): true" in report,
                "V2 verification")
        return certs[0]

    # Reuse exactly two previous test archives. Never accept a package name or signer from the device.
    sums = pin(batch / "SHA256SUMS", expected).read_text().splitlines()
    stage = tmp / "stage"
    stage.mkdir()
    good, changed = stage / "holder.apk", stage / "changed.apk"
    for p in (good, changed):
        shutil.copyfile(batch / p.name, p)
        require(sums.count(digest(p) + "  " + p.name) == 1, "fixture pin")
    require(good.stat().st_size == changed.stat().st_size and digest(good) != digest(changed), "control")
    pre = frozen / "prebuilts"
    pins = runpy.run_path(str(pin(BASE / "sdk-identity-trial/build.py",
                  "1592aa4899486039b3995246ad281f863f021ad540c75d7194c29db3114c345e")))["PINS"]
    sdk, aapt, align, r8 = [pin(pre / "sdk" / n, h) for n, h in pins.items()]
    j = pre / "jdk/jdk21/linux-x86/bin"
    sig = pin(pre / "sdk/tools/linux/lib/apksigner.jar",
              "9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9")
    sigcmd = [j / "java", "-jar", sig]
    trusted = signer(good)
    require(signer(changed) == trusted, "fixture signer")
    for p in (good, changed):
        tree = run(aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", p)
        require(holder in tree and re.findall(r"E: ([\w-]+)", tree) == ["manifest", "uses-sdk", "application"]
                and "permission" not in tree and "sharedUser" not in tree, "holder manifest")
        with ZipFile(p) as z:
            require(sorted(z.namelist()) == ["AndroidManifest.xml", "gmscompat_config", "resources.arsc"],
                    "holder contents")

    prior = BASE / "sdk-delivery"
    for name, sha in {
        "check.py": "a20bd23eb532f40d4a012ac847f7ae97fb277540d989c563cb6cc0488a4c44c5",
        "Installed.java.in": "17cb50fb806f4206813eba5c8dc2a1ab552ee081c5497a7ab092b5e45387d5a3",
        "Framework.java.in": "80d8fd12224dd989884874cb0e6afe3a4d9b1571342655de03f145fa43663fa1",
        "Smoke.java": "a83b3e878cba940ad74f5c72b36984c7398bdf778e88f3562fedaef42109554e",
    }.items():
        pin(prior / name, sha)
    baseline = run(sys.executable, "-IBc", 'import sys,runpy; from pathlib import Path; '
                   'runpy.run_path(sys.argv[1])["test"](*map(Path,sys.argv[2:]))',
                   prior / "check.py", frozen, stock, host, catalog, cache, tmp)
    require("83 delivery rejections" in baseline, "baseline replay")
    config = pin(tmp / "179", "696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd").read_bytes()
    for p, blob in ((good, config), (changed, bytes([config[0] ^ 1]) + config[1:])):
        with ZipFile(p) as z:
            require(z.read("gmscompat_config") == blob, "payload")
    replace(tmp / "PinnedHolder.java", {
        old["SOURCE"]: holder, "targetSdkVersion == 37": "targetSdkVersion == 36",
        "APK_SIZE = 24755": f"APK_SIZE = {good.stat().st_size}",
        "names.size() <= 13": "names.size() <= 3", "names.size() == 13": "names.size() == 3",
        "4a6d49e99c7b72b4d780780da40aec87a992fcba810b1aa30cb1ab64b61e5ee4": digest(good),
        "6ebb65c5daa95641f7a774ea35d26ff251575cb32e34a8a5d655b2742b57321f": trusted,
        "Selection initial = new Selection(pm);": "Selection initial = new Selection(pm); Live.selected();",
        "initial.recheck(pm);": "Live.beforeRecheck(); initial.recheck(pm);",
    })
    javac = [j / "javac", "--release", "17", "-proc:none", "-sourcepath", ""]
    classes = tmp / "reader"
    run(*javac, "-cp", sdk, "-d", classes, "PinnedHolder.java", "GmsCompatConfigParser.java",
        BASE / "sdk-holder-parser/Probe.java", HERE / "Run.java", HERE / "Live.java")
    replace(tmp / "ApplicationInfo.java", {"targetSdkVersion = 37": "targetSdkVersion = 36"})
    replace(tmp / "PackageManager.java", {old["SOURCE"]: holder})
    cp = f"{tmp}/test:{classes}:{sig}:{sdk}"
    fixtures = [block.split("\n", 1)[0] for block in
                (prior / "Framework.java.in").read_text().split("// FILE ")[1:]]
    run(*javac, "-cp", cp, "-d", "shims", *fixtures, prior / "Smoke.java", HERE / "Test.java")
    test = [j / "java", "-cp", f"{tmp}/shims:{cp}"]
    shutil.copyfile(tmp / "179", stage / "179")
    require("83 delivery rejections" in run(*test, old["JAVA"] + "Smoke", cwd=stage), "synthetic replay")
    (stage / "base.apk").unlink()
    run(*test, old["JAVA"] + "Test", cwd=stage)

    vm = [j / "java", "-cp", r8]
    run(*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
        "--output", "reader.zip", *sorted(classes.rglob("*.class")))
    run(*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check",
        "--lib", sdk, "--source", "reader.zip")
    with ZipFile(tmp / "reader.zip") as z:
        dex = z.read("classes.dex")
        require(z.namelist() == ["classes.dex"] and holder.encode() in dex and not any(
            x in dex for x in (old["SOURCE"].encode(), config, b"holder.bin", b"ClassLoader",
                               b"Ljava/lang/reflect/", b"apksig", b"Landroid/util/Log;", b"Ljava/net/",
                               b"/Test;", b"/Smoke;", b"sendBroadcast", b"startService")), "reader DEX")
    xml = tmp / "AndroidManifest.xml"
    xml.write_text(old["manifest"](True, 1).replace(old["APP"] + "reader", READER)
                   .replace("<activity ", '<activity android:launchMode="singleTop" ')
                   .replace("Delivery reader trial", "Delivery live trial"))
    run(aapt, "link", "-I", sdk, "--manifest", xml, "-o", "raw.apk")
    with ZipFile(tmp / "raw.apk", "a") as z:
        z.writestr(ZipInfo("classes.dex"), dex)
    run(align, "4", "raw.apk", "aligned.apk")
    key, cert = old["disposable"](tmp, "live")
    apk = tmp / "live.apk"
    run(*sigcmd, "sign", "--key", key, "--cert", cert, "--v1-signing-enabled", "false",
        "--v2-signing-enabled", "true", "--v3-signing-enabled", "false",
        "--v4-signing-enabled", "false", "--out", apk, "aligned.apk")
    require(signer(apk) == digest(cert) != trusted, "live signer separation")
    run(align, "-c", "4", apk)
    with ZipFile(apk) as z:
        require(sorted(z.namelist()) == ["AndroidManifest.xml", "classes.dex", "resources.arsc"]
                and z.read("classes.dex") == dex, "APK inventory")
    tree = run(aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", apk)
    require(re.findall(r"E: ([\w-]+)", tree) == ["manifest", "uses-sdk", "queries", "package",
                                                "application", "activity"]
            and holder in tree and READER in tree and "launchMode" in tree
            and "permission" not in tree and "sharedUser" not in tree, "manifest surface")
    return apk


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("frozen", "stock", "host", "catalog", "cache", "batch", "batch_sums_sha256", "output"):
        cli.add_argument(arg, type=str if arg == "batch_sums_sha256" else Path)
    *inputs, expected, output = vars(cli.parse_args()).values()
    inputs = [p.resolve(strict=True) for p in inputs]
    root = output.parent.resolve(strict=True)
    require(root.stat().st_uid == os.getuid() and not root.stat().st_mode & 0o077
            and not any(root.is_relative_to(p) for p in [*inputs, HERE.parents[2]])
            and not output.exists() and not output.is_symlink(), "need fresh private external output")
    with TemporaryDirectory(dir=root) as scratch:
        apk = build(*inputs, expected, Path(scratch))
        output.mkdir(mode=0o700)
        shutil.copyfile(apk, output / apk.name)
        (output / "SHA256SUMS").write_text(f"{digest(apk)}  {apk.name}\n")
        for published in output.iterdir():
            published.chmod(0o600)
    print("PASS host selection, replacement, race and stale-metadata control, timeout, SDK 36 DEX, V2")
