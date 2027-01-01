"""Build a private, disposable API 36 installed-configuration trial. No device access."""
import argparse
from datetime import datetime, timedelta, timezone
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

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import rsa

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
APP = "org.redmagicworkstation.deliverytrial."
JAVA = "org.redmagicworkstation.holderparser."
SOURCE = "app.grapheneos.gmscompat.config"
SYNTHETIC = APP + "holder"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def pin(p, expected):
    require(digest(p) == expected, "input changed " + p.name)
    return p


def disposable(tmp, label):
    key = rsa.generate_private_key(65537, 2048)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Disposable")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=7))
            .sign(key, hashes.SHA256()))
    priv, pub = tmp / (label + ".pk8"), tmp / (label + ".der")
    priv.write_bytes(key.private_bytes(ser.Encoding.DER, ser.PrivateFormat.PKCS8, ser.NoEncryption()))
    pub.write_bytes(cert.public_bytes(ser.Encoding.DER))
    priv.chmod(0o600)
    return priv, pub


def manifest(reader, version):
    name = APP + "reader" if reader else SYNTHETIC
    query = f'<queries><package android:name="{SYNTHETIC}"/></queries>' if reader else ""
    run = f'''<activity android:name="{JAVA}Run" android:exported="true"
              android:excludeFromRecents="true"/>''' if reader else ""
    return f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android"
            package="{name}" android:versionCode="{version}" android:versionName="{version}">
        <uses-sdk android:minSdkVersion="{36 if reader else 32}" android:targetSdkVersion="36"/>
        {query}
        <application android:hasCode="{str(reader).lower()}" android:allowBackup="false"
                android:label="Delivery {'reader' if reader else 'holder'} trial">{run}</application>
    </manifest>'''


def replace(p, edits):
    s = p.read_text()
    for src, dst in edits.items():
        require(s.count(src) == 1, "unexpected template " + p.name)
        s = s.replace(src, dst)
    p.write_text(s)


def build(frozen, stock, host, catalog, cache, tmp):
    def run(*cmd, cwd=tmp):
        result = subprocess.run(cmd, cwd=cwd, timeout=180, stdin=subprocess.DEVNULL,
                                capture_output=True, env=dict(PATH="/usr/bin:/bin", HOME=str(tmp),
                                TMPDIR=str(tmp), LC_ALL="C.UTF-8",
                                JAVA_TOOL_OPTIONS="-Xmx384m -XX:ActiveProcessorCount=2"))
        require(result.returncode == 0, "failed " + Path(cmd[0]).name + " at " + str(sys._getframe(1).f_lineno))
        return result.stdout.decode()

    prior = BASE / "sdk-delivery"
    for filename, sha in {
        "check.py": "a20bd23eb532f40d4a012ac847f7ae97fb277540d989c563cb6cc0488a4c44c5",
        "Installed.java.in": "17cb50fb806f4206813eba5c8dc2a1ab552ee081c5497a7ab092b5e45387d5a3",
        "Framework.java.in": "80d8fd12224dd989884874cb0e6afe3a4d9b1571342655de03f145fa43663fa1",
        "Smoke.java": "a83b3e878cba940ad74f5c72b36984c7398bdf778e88f3562fedaef42109554e",
    }.items():
        pin(prior / filename, sha)
    baseline = run(sys.executable, "-IBc", 'import sys,runpy; from pathlib import Path; '
                   'runpy.run_path(sys.argv[1])["test"](*map(Path,sys.argv[2:]))',
                   prior / "check.py", frozen, stock, host, catalog, cache, tmp)
    require("83 delivery rejections" in baseline, "baseline replay")
    config = pin(tmp / "179", "696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd").read_bytes()
    pre = frozen / "prebuilts"
    pins = runpy.run_path(str(pin(BASE / "sdk-identity-trial/build.py",
                        "1592aa4899486039b3995246ad281f863f021ad540c75d7194c29db3114c345e")))["PINS"]
    sdk, aapt, align, r8 = [pin(pre / "sdk" / n, h) for n, h in pins.items()]
    j = pre / "jdk/jdk21/linux-x86/bin"
    sig = pin(pre / "sdk/tools/linux/lib/apksigner.jar",
              "9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9")
    signer = [j / "java", "-jar", sig]
    stage = tmp / "trial"
    stage.mkdir()

    def package(label, version, keys, blob):
        reader = label == "reader"
        extra = "classes.dex" if reader else "gmscompat_config"
        p = stage / (label + ".apk")
        unsigned, aligned = tmp / (label + "-raw.apk"), tmp / (label + "-aligned.apk")
        xml = tmp / "AndroidManifest.xml"
        xml.write_text(manifest(reader, version))
        run(aapt, "link", "-I", sdk, "--manifest", xml, "-o", unsigned)
        with ZipFile(unsigned, "a") as z:
            z.writestr(ZipInfo(extra), blob)
        run(align, "4", unsigned, aligned)
        key, cert = keys
        run(*signer, "sign", "--key", key, "--cert", cert, "--v1-signing-enabled", "false",
            "--v2-signing-enabled", "true", "--v3-signing-enabled", "false",
            "--v4-signing-enabled", "false", "--out", p, aligned)
        report = run(*signer, "verify", "--verbose", "--print-certs", p)
        require(re.findall(r"Signer #\d+ certificate SHA-256 digest: (\w+)", report) == [digest(cert)]
                and "Verified using v2 scheme (APK Signature Scheme v2): true" in report, "V2 signer")
        run(align, "-c", "4", p)
        with ZipFile(p) as z:
            require(sorted(z.namelist()) == sorted(["AndroidManifest.xml", "resources.arsc", extra])
                    and z.read(extra) == blob, "APK inventory")
        tree = run(aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", p)
        elements = re.findall(r"E: ([\w-]+)", tree)
        expected = ["manifest", "uses-sdk", "queries", "package", "application", "activity"] if reader else [
                    "manifest", "uses-sdk", "application"]
        require(elements == expected and SYNTHETIC in tree and (not reader or APP + "reader" in tree)
                and "permission" not in tree and "sharedUser" not in tree, "manifest surface")
        return p

    trusted, foreign, reader = [disposable(tmp, label) for label in ("a", "b", "c")]
    require(len({digest(pair[1]) for pair in (trusted, foreign, reader)}) == 3, "trial signer separation")
    good = package("holder", 179, trusted, config)
    changed = package("changed", 179, trusted, bytes([config[0] ^ 1]) + config[1:])
    require(changed.stat().st_size == good.stat().st_size, "same-length control")
    package("update", 180, trusted, config)
    package("foreign", 179, foreign, config)
    replace(tmp / "PinnedHolder.java", {
        SOURCE: SYNTHETIC, "private static final String NAME": "static final String NAME",
        "targetSdkVersion == 37": "targetSdkVersion == 36",
        "APK_SIZE = 24755": f"APK_SIZE = {good.stat().st_size}",
        "names.size() <= 13": "names.size() <= 3", "names.size() == 13": "names.size() == 3",
        "4a6d49e99c7b72b4d780780da40aec87a992fcba810b1aa30cb1ab64b61e5ee4": digest(good),
        "6ebb65c5daa95641f7a774ea35d26ff251575cb32e34a8a5d655b2742b57321f": digest(trusted[1]),
    })
    javac = [j / "javac", "--release", "17", "-proc:none", "-sourcepath", ""]
    classes = tmp / "reader"
    probe = BASE / "sdk-holder-parser/Probe.java"
    run(*javac, "-cp", sdk, "-d", classes, "PinnedHolder.java", "GmsCompatConfigParser.java",
        probe, HERE / "Run.java")
    vm = [j / "java", "-cp", r8]
    run(*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
        "--output", "reader.zip", *sorted(classes.rglob("*.class")))
    run(*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check",
        "--lib", sdk, "--source", "reader.zip")
    with ZipFile(tmp / "reader.zip") as z:
        dex = z.read("classes.dex")
        require(z.namelist() == ["classes.dex"] and SYNTHETIC.encode() in dex and not any(
            x in dex for x in (SOURCE.encode(), config, b"holder.bin", b"ClassLoader", b"Ljava/lang/reflect/",
                               b"apksig", b"Landroid/util/Log;", b"Ljava/net/", b"/Batch;", b"/Smoke;")),
            "reader DEX")
    package("reader", 1, reader, dex)

    replace(tmp / "ApplicationInfo.java", {"targetSdkVersion = 37": "targetSdkVersion = 36"})
    replace(tmp / "PackageManager.java", {SOURCE: SYNTHETIC})
    cp = f"{tmp}/test:{classes}:{sig}:{sdk}"
    # Recompile all fixture users of the inlined package-name constant.
    fixtures = [block.split("\n", 1)[0] for block in
                (prior / "Framework.java.in").read_text().split("// FILE ")[1:]]
    run(*javac, "-cp", cp, "-d", "shims", *fixtures, prior / "Smoke.java", HERE / "Batch.java")
    test = [j / "java", "-cp", f"{tmp}/shims:{cp}"]
    shutil.copyfile(tmp / "179", stage / "179")
    require("83 delivery rejections" in run(*test, JAVA + "Smoke", cwd=stage), "synthetic replay")
    (stage / "base.apk").unlink()
    run(*test, JAVA + "Batch", cwd=stage)
    return [stage / (name + ".apk") for name in ("reader", "holder", "changed", "update", "foreign")]


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("frozen", "stock", "host", "catalog", "cache", "output"):
        cli.add_argument(arg, type=Path)
    *inputs, output = vars(cli.parse_args()).values()
    inputs = [p.resolve(strict=True) for p in inputs]
    root = output.parent.resolve(strict=True)
    require(root.stat().st_uid == os.getuid() and not root.stat().st_mode & 0o077
            and not any(root.is_relative_to(p) for p in [*inputs, HERE.parents[2]])
            and not output.exists() and not output.is_symlink(), "need fresh private external output")
    with TemporaryDirectory(dir=root) as scratch:
        artifacts = build(*inputs, Path(scratch))
        output.mkdir(mode=0o700)
        for p in artifacts:
            shutil.copyfile(p, output / p.name)
        (output / "SHA256SUMS").write_text("".join(f"{digest(p)}  {p.name}\n" for p in artifacts))
        for published in output.iterdir():
            published.chmod(0o600)
    print("PASS original + synthetic 83 denials each, signed batch replay, SDK 36 DEX, five V2 packages")
