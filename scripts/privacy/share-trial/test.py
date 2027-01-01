"""Build two disposable Android 16 URI trial apps offline with one ephemeral signer."""
import argparse
import os
from hashlib import sha256
from pathlib import Path
import secrets
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
BASE = "org.redmagicworkstation.share"


def manifest(role):
    peer, extra, provider = "donor", "", ""
    if role == "Donor":
        peer = "reader"
        extra = """<intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>"""
        provider = f"""<provider android:name="{BASE}.Markers" android:exported="false"
            android:authorities="{BASE}.donor.markers" android:grantUriPermissions="true"/>"""
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
        package="{BASE}.{role.lower()}">
    <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
    <queries><package android:name="{BASE}.{peer}"/></queries>
    <application android:allowBackup="false" android:usesCleartextTraffic="false"
        android:label="Tiro Share {role}" android:theme="@android:style/Theme.Material.Light.NoActionBar">
        <activity android:name="{BASE}.{role}" android:exported="true">
            {extra}
        </activity>
        {provider}
    </application>
</manifest>"""


def pin(root, name, expected):
    path = root / name
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("Unexpected build input " + name)
    return path


def build(frozen, stock, output, tmp):
    sdk = pin(frozen, "prebuilts/sdk/36/public/android.jar",
              "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    core = pin(sdk.parent, "core-for-system-modules.jar",
               "4afd3df39082ca1ca32a1effeaff7971d878e75bd01a68a4205c105deec4c559")
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86"
    java = pin(jdk, "bin/java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    javac = pin(jdk, "bin/javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    pin(jdk, "lib/modules", "4bddbec43a2fbf497528b9b0227a285e80c015c825921dc7a4181bdb4176ad36")
    tools = stock / "host/linux-x86"
    aapt = pin(tools, "bin/aapt2", "b1780a9109c450912a75cd3b6ff7e8eac9cb02533bd771f0bdc43762c38e9811")
    r8 = pin(tools, "framework/r8.jar", "2d2f525bac1c12f8f67fef2216d8333bb49333114a33820badc5d29ad7f42699")
    d8 = pin(tools, "framework/d8.jar", "a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc")

    align = pin(tools, "bin/zipalign", "5bd0a7ac65cb4901058d9aaa49e88b905010338964c4e2ae00afdb39e5d8f2f8")
    signer = pin(tools, "framework/apksigner.jar",
                 "3eddf6fcaf31c0fcbfab9998cbf75962becd8bc480ea433a0d740a02b20684a7")
    keytool = pin(jdk, "bin/keytool", "800b6e5b5532d957166dd0cd6877c217dc16dc4e1b612e1f7545334dec45e63a")
    password = secrets.token_hex(32)

    def run(*cmd, key=False):
        env = dict(PATH="/usr/bin:/bin", HOME=str(tmp), TMPDIR=str(tmp), LC_ALL="C.UTF-8")
        if key:
            env["TRIAL_PASS"] = password
        return subprocess.run(cmd, cwd=tmp, check=True, timeout=90,
                              env=env, stdout=subprocess.PIPE).stdout

    vm = ["-Djava.io.tmpdir=" + str(tmp), "-XX:-UsePerfData", "-XX:ActiveProcessorCount=2", "-Xmx384m"]
    compiler = [javac, *("-J" + opt for opt in vm), "-proc:none"]
    marker = HERE / "Marker.java"
    run(*compiler, "--release", "17", "-d", "host", marker, HERE / "HostTest.java")
    print(run(java, *vm, "-cp", "host", BASE + ".HostTest").decode().strip())
    run(keytool, *("-J" + opt for opt in vm), "-genkeypair", "-keystore", "trial.p12", "-alias",
        "trial", "-storepass:env", "TRIAL_PASS", "-keyalg", "RSA", "-keysize", "3072",
        "-dname", "CN=Disposable Trial", "-validity", "7", "-noprompt", key=True)
    fingerprints = []
    for role in ("Donor", "Reader"):
        sources = [marker, HERE / "Trial.java", HERE / (role + ".java")]
        if role == "Donor":
            sources.append(HERE / "Markers.java")
        code = "\n".join(path.read_text() for path in sources)
        if any(s in code for s in ("Log.", "System.", "requestPermissions(", ".grantUriPermission(",
                                   "getSharedPreferences(", "openFileOutput(", ".setData(", ".setFlags(",
                                   "addFlags(WRITE)", ".query(", ".delete(", ".insert(", ".update(")):
            raise ValueError("Review side effects")
        if ((role == "Donor" and not (code.count(".setClipData(") == code.count(".addFlags(READ)") == 1
                and 'i.setClipData(ClipData.newRawUri("Marker", ONE))' in code
                and "revokeUriPermission(ONE, READ)" in code)) or
                (role == "Reader" and ("setClipData(" in code or code.count("check(false)") != 2
                                       or code.count("check(true)") != 1))):
            raise ValueError("Review URI flow")
        run(*compiler, "-Xlint:-options", "-source", "8", "-target", "8", "-bootclasspath", f"{sdk}:{core}",
            "-cp", sdk, "-d", role, *sources)
        dex = tmp / (role + ".zip")
        run(java, *vm, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
            "--lib", sdk, "--output", dex, *sorted((tmp / role).rglob("*.class")))
        run(java, *vm, "-cp", r8, "com.android.tools.r8.tracereferences.TraceReferences",
            "--check", "--lib", sdk, "--source", dex)
        (tmp / "AndroidManifest.xml").write_text(manifest(role))
        shell = tmp / (role + "-shell.apk")
        run(aapt, "link", "-I", sdk, "--manifest", "AndroidManifest.xml", "-o", shell)
        apk = tmp / (role + "-unsigned.apk")
        with ZipFile(shell) as z, ZipFile(dex) as d, ZipFile(apk, "x") as out:
            if sorted(z.namelist()) != ["AndroidManifest.xml", "resources.arsc"] or d.namelist() != ["classes.dex"]:
                raise ValueError("Unexpected payload")
            for source in (z, d):
                for name in source.namelist():
                    out.writestr(ZipInfo(name), source.read(name))
        aligned = tmp / (role + "-aligned.apk")
        signed = tmp / (role + ".apk")
        run(align, "4", apk, aligned)
        run(java, *vm, "-jar", signer, "sign", "--ks", "trial.p12", "--ks-pass", "env:TRIAL_PASS",
            "--v4-signing-enabled", "false", "--out", signed, aligned, key=True)
        run(align, "-c", "4", signed)
        proof = run(java, *vm, "-jar", signer, "verify", "--print-certs", signed)
        cert, = [line for line in proof.splitlines() if b"certificate SHA-256 digest:" in line]
        fingerprints.append(cert)
        tree = run(aapt, "dump", "xmltree", signed, "--file", "AndroidManifest.xml")
        if (any(word in tree for word in (b"permission", b"sharedUserId", b"E: service", b"E: receiver"))
                or tree.count(b"E: intent-filter ") != int(role == "Donor")
                or tree.count(b"E: activity ") != 1 or tree.count(b"E: provider ") != int(role == "Donor")
                or (BASE + "." + role.lower()).encode() not in tree):
            raise ValueError("Unexpected permission or component")
        if role == "Donor":
            provider = tree.split(b"E: provider ")[1]
            if not (b".donor.markers" in provider and b"android:exported(0x01010010)=false" in provider
                    and b"android:grantUriPermissions(0x0101001b)=true" in provider):
                raise ValueError("Unexpected provider configuration")
        print(role, "verified", sha256(signed.read_bytes()).hexdigest())
    if fingerprints[0] != fingerprints[1]:
        raise ValueError("Different signers")
    if output:
        output.mkdir(mode=0o700)
        for name in ("Donor.apk", "Reader.apk"):
            with (output / name).open("xb") as dst:
                dst.write((tmp / name).read_bytes())


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("stock_out", type=Path)
    parser.add_argument("--output", type=Path, help="fresh private directory outside repository")
    args = parser.parse_args()
    if args.output and args.output.resolve().is_relative_to(HERE.parents[2]):
        parser.error("Choose a private external output directory")
    with TemporaryDirectory() as scratch:
        build(args.frozen.resolve(), args.stock_out.resolve(), args.output, Path(scratch).resolve())
