"""Build an unsigned API 36 self-only first-start probe twice offline."""
from hashlib import sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import struct
import subprocess
import sys
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent


def require(condition, reason):
    if not condition:
        raise SystemExit(reason)


def build(frozen, stock, tmp, *, factory=False):
    root = HERE / "factory" if factory else HERE

    def pin(root, path, digest):
        file = root / path
        require(sha256(file.read_bytes()).hexdigest() == digest, "tool drift " + path)
        return file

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
    d8 = pin(tools, "framework/d8.jar", "a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc")

    def run(*args):
        return subprocess.run(args, cwd=tmp, check=True, timeout=90, stdout=subprocess.PIPE, env={
            "PATH": "/usr/bin:/bin", "HOME": str(tmp), "TMPDIR": str(tmp), "LANG": "C.UTF-8"
        }).stdout

    vm = [f"-Djava.io.tmpdir={tmp}", "-XX:-UsePerfData", "-XX:ActiveProcessorCount=2", "-Xmx384m"]
    run(javac, *("-J" + x for x in vm), "-proc:none", "-source", "8", "-target", "8",
        "-bootclasspath", f"{sdk}:{core}", "-cp", sdk, "-d", "app", *sorted((root / "src").glob("*.java")))
    run(java, *vm, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
        "--lib", sdk, "--output", "dex.zip", *sorted((tmp / "app").rglob("*.class")))
    run(java, *vm, "-cp", d8, "com.android.tools.r8.tracereferences.TraceReferences",
        "--check", "--lib", sdk, "--source", "dex.zip")
    run(aapt, "link", "-I", sdk, "--manifest", root / "AndroidManifest.xml", "-o", "manifest.apk")
    apk = tmp / "candidate.apk"
    with ZipFile(tmp / "manifest.apk") as z, ZipFile(tmp / "dex.zip") as d, ZipFile(apk, "x") as output:
        require(sorted(z.namelist()) == ["AndroidManifest.xml", "resources.arsc"]
                 and d.namelist() == ["classes.dex"], "payload drift")
        for source in (z, d):
            for name in source.namelist():
                # Android alignment extra field. Entries have ASCII names and no compression.
                info = ZipInfo(name)
                padding = -(output.fp.tell() + 30 + len(name) + 6) % 4
                info.extra = struct.pack("<HHH", 0xd935, 2 + padding, 4) + bytes(padding)
                output.writestr(info, source.read(name))
    with ZipFile(apk) as z:
        require(all((i.header_offset + 30 + len(i.filename) + len(i.extra)) % 4 == 0
                    for i in z.infolist()) and z.testzip() is None, "bad payload or alignment")
    tree = run(aapt, "dump", "xmltree", apk, "--file", "AndroidManifest.xml").decode()
    elements = [line.strip().split()[1] for line in tree.splitlines()
                if line.strip().startswith("E: ")]
    package = "org.redmagicworkstation." + ("launchorder" if factory else "firststart")
    expected = ["manifest", "uses-sdk", "application", "activity"] + (["provider"] if factory else [])
    require(elements == expected
            and "sharedUserId" not in tree and "debuggable" not in tree and "testOnly" not in tree
            and f'"{package}"' in tree and '".Sample"' in tree
            and ":allowBackup(0x01010280)=false" in tree
            and ":minSdkVersion(0x0101020c)=36" in tree and ":targetSdkVersion(0x01010270)=36" in tree,
            "unexpected manifest or SDK")
    activity = tree.split("E: activity ")[1]
    probe = '".Sample$Probe"' if factory else '".Probe"'
    if factory:
        activity, provider = activity.split("E: provider ")
        require('".Sample$Factory"' in tree and ":appComponentFactory(" in tree
                and '".Sample$Startup"' in provider and ':exported(0x01010010)=false' in provider
                and f'"{package}.startup"' in provider and ":grantUriPermissions(" in provider
                and "=true" not in provider, "unexpected provider or factory")
    require(probe in activity and ':exported(0x01010010)=true' in activity
            and tree.count(":permission(") == 1
            and ':permission(0x01010006)="android.permission.DUMP"' in activity,
            "unexpected launch guard")
    return apk.read_bytes()


if __name__ == "__main__":
    os.umask(0o077)
    factory = sys.argv[4:] == ["--factory"]
    if len(sys.argv) != 4 and not factory:
        sys.exit("test.py FROZEN STOCK_OUT PRIVATE_OUTPUT [--factory]")
    frozen, stock = (Path(arg).resolve(strict=True) for arg in sys.argv[1:3])
    scratch = Path(sys.argv[3]).resolve()
    require(not any(scratch.is_relative_to(root) for root in (frozen, stock, HERE.parents[2])),
            "use a fresh private directory")
    scratch.mkdir(mode=0o700)
    with TemporaryDirectory(dir=scratch) as folder:
        payload = build(frozen, stock, Path(folder), factory=factory)
    with TemporaryDirectory(dir=scratch) as folder:
        require(payload == build(frozen, stock, Path(folder), factory=factory), "rebuild mismatch")
    name = "launch-order" if factory else "first-start"
    with (scratch / (name + "-unsigned.apk")).open("xb") as dest:
        os.fchmod(dest.fileno(), 0o600)
        dest.write(payload)
    print("Identical unsigned APKs", sha256(payload).hexdigest())
