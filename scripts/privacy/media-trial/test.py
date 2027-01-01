"""Offline API 36 marker trial. Output is optional and always unsigned."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
BASE = "org.redmagicworkstation.media"


def pin(root, name, expected):
    path = root / name
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("Unexpected build input " + name)
    return path


def manifest(role, label):
    peer = "producer" if role == "Consumer" else "consumer"
    queries = f'<package android:name="{BASE}.{peer}"/>'
    if role == "Consumer":
        queries += '<package android:name="com.android.providers.media.module"/>'
    launcher = "" if role == "Consumer" else """
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>"""
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{BASE}.{role.lower()}">
    <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
    <queries>{queries}</queries>
    <application android:allowBackup="false" android:usesCleartextTraffic="false"
        android:label="Tiro {label}" android:theme="@android:style/Theme.Material.Light.NoActionBar">
        <activity android:name="{BASE}.{role}" android:exported="true">
            {launcher}
        </activity>
    </application>
</manifest>
"""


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

    def run(*cmd):
        return subprocess.run(cmd, cwd=tmp, check=True, timeout=60, stdout=subprocess.PIPE,
                              env={"PATH": "/usr/bin:/bin", "HOME": str(tmp), "TMPDIR": str(tmp),
                                   "LC_ALL": "C.UTF-8"}).stdout

    vm = ["-Djava.io.tmpdir=" + str(tmp), "-XX:-UsePerfData", "-XX:ActiveProcessorCount=2", "-Xmx384m"]
    compiler = [javac, *("-J" + opt for opt in vm), "-proc:none"]
    markers = HERE / "Markers.java"
    probe = HERE / "Probe.java"
    run(*compiler, "--release", "17", "-d", "host", markers, probe, HERE / "HostTest.java")
    print(run(java, *vm, "-Djava.awt.headless=true", "-cp", "host", BASE + ".HostTest").decode().strip())
    for role, label in [("Producer", "Markers"), ("Consumer", "Pick")]:
        sources = [markers, HERE / "Trial.java", HERE / (role + ".java")]
        if role == "Consumer":
            sources.append(probe)
        activity = (HERE / (role + ".java")).read_text()
        code = "\n".join(path.read_text() for path in sources)
        if any(s in code for s in ("Log.", "System.out", "System.err", "requestPermissions(",
                                   "takePersistableUriPermission", "grantUriPermission(", "setClipData(", "setData(",
                                   "getSharedPreferences(", "openFileOutput(")):
            raise ValueError("Review side effects")
        if role == "Consumer" and (
                any(s in code for s in (".query(", ".update(", ".insert(", ".delete(")) or
                code.count(".openFileDescriptor(") != 1 or
                '.openFileDescriptor(control, "r")' not in activity or activity.count("if (!denied()) return;") != 2):
            raise ValueError("Review consumer scope")
        if role == "Producer" and (code.count(".putExtra(") != 1 or
                                   ".putExtra(CONTROL, ContentUris.parseId(rows.get(Markers.ORANGE)))" not in code
                                   or any(s in activity for s in (".addFlags(", ".setFlags(", ".putExtras("))):
            raise ValueError("Review publisher control handoff")
        run(*compiler, "-source", "8", "-target", "8", "-bootclasspath", f"{sdk}:{core}",
            "-cp", sdk, "-d", role, *sources)
        dex = tmp / (role + ".zip")
        run(java, *vm, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
            "--lib", sdk, "--output", dex, *sorted((tmp / role).rglob("*.class")))
        run(java, *vm, "-cp", r8, "com.android.tools.r8.tracereferences.TraceReferences",
            "--check", "--lib", sdk, "--source", dex)
        (tmp / "AndroidManifest.xml").write_text(manifest(role, label))
        shell = tmp / (role + "-shell.apk")
        run(aapt, "link", "-I", sdk, "--manifest", "AndroidManifest.xml", "-o", shell)
        apk = tmp / (role + "-unsigned.apk")
        with ZipFile(shell) as z, ZipFile(dex) as d, ZipFile(apk, "x") as out:
            if sorted(z.namelist()) != ["AndroidManifest.xml", "resources.arsc"] or d.namelist() != ["classes.dex"]:
                raise ValueError("Unexpected payload")
            for source in (z, d):
                for name in source.namelist():
                    # Stored resources. Final alignment is left to an emulator lab.
                    out.writestr(ZipInfo(name), source.read(name))
        tree = run(aapt, "dump", "xmltree", apk, "--file", "AndroidManifest.xml")
        if (any(word in tree for word in (b"permission", b"sharedUserId", b"E: service",
                                          b"E: provider", b"E: receiver")) or
                tree.count(b"E: intent-filter ") != int(role == "Producer") or
                tree.count(b"E: activity ") != 1 or (BASE + "." + role.lower()).encode() not in tree):
            raise ValueError("Unexpected component or permission")
        print(role, "unsigned", sha256(apk.read_bytes()).hexdigest())
    if output:
        output.mkdir(mode=0o700)
        for apk in tmp.glob("*-unsigned.apk"):
            with (output / apk.name).open("xb") as destination:
                destination.write(apk.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("stock_out", type=Path)
    parser.add_argument("--output", type=Path, help="fresh private directory outside the repository")
    args = parser.parse_args()
    if args.output and args.output.resolve().is_relative_to(HERE.parents[2]):
        parser.error("Choose a private directory outside this repository")
    with TemporaryDirectory() as scratch:
        build(args.frozen.resolve(), args.stock_out.resolve(), args.output, Path(scratch).resolve())
