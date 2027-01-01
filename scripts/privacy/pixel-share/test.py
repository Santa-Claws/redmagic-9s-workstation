"""Offline APK and Android 16 host check for the pixel-only share candidate."""
from hashlib import sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "android-lab"))
import host


def build(frozen, stock, tmp):
    def pin(root, path, digest):
        file = root / path
        host.require(sha256(file.read_bytes()).hexdigest() == digest, "tool drift " + path)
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
    r8 = pin(tools, "framework/r8.jar", "2d2f525bac1c12f8f67fef2216d8333bb49333114a33820badc5d29ad7f42699")
    d8 = pin(tools, "framework/d8.jar", "a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc")

    def run(*args):
        return subprocess.run(args, cwd=tmp, check=True, timeout=90, stdout=subprocess.PIPE, env={
            "PATH": "/usr/bin:/bin", "HOME": str(tmp), "TMPDIR": str(tmp), "LANG": "C.UTF-8"
        }).stdout

    vm = [f"-Djava.io.tmpdir={tmp}", "-XX:-UsePerfData", "-XX:ActiveProcessorCount=2", "-Xmx384m"]
    run(javac, *("-J" + x for x in vm), "-proc:none", "-source", "8", "-target", "8",
        "-bootclasspath", f"{sdk}:{core}", "-cp", sdk, "-d", "app", *sorted((HERE/"src").glob("*.java")))
    run(java, *vm, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
        "--lib", sdk, "--output", "dex.zip", *sorted((tmp / "app").rglob("*.class")))
    run(java, *vm, "-cp", r8, "com.android.tools.r8.tracereferences.TraceReferences",
        "--check", "--lib", sdk, "--source", "dex.zip")
    run(aapt, "link", "-I", sdk, "--manifest", HERE / "AndroidManifest.xml", "-o", "manifest.apk")
    apk = tmp / "candidate.apk"
    with ZipFile(tmp / "manifest.apk") as z, ZipFile(tmp / "dex.zip") as d, ZipFile(apk, "x") as output:
        host.require(sorted(z.namelist()) == ["AndroidManifest.xml", "resources.arsc"]
                     and d.namelist() == ["classes.dex"], "payload drift")
        for source in (z, d):
            for name in source.namelist():
                output.writestr(ZipInfo(name), source.read(name))
    tree = run(aapt, "dump", "xmltree", apk, "--file", "AndroidManifest.xml").decode()
    host.require(not any(token in tree for token in ("permission", "sharedUserId", "E: service",
                                                      "E: receiver", "E: activity-alias"))
                 and tree.count("E: activity ") == tree.count("E: provider ") == 1
                 and tree.count("E: intent-filter ") == 1 and ":testOnly(0x01010272)=true" in tree
                 and ":enableOnBackInvokedCallback(0x0101066c)=true" in tree
                 and ":allowBackup(0x01010280)=false" in tree and '".ShareActivity"' in tree,
                 "unexpected permission or component")
    provider = tree.split("E: provider ")[1].split("E: activity ")[0]
    host.require('".CopyProvider"' in provider and ':exported(0x01010010)=false' in provider
                 and ':grantUriPermissions(0x0101001b)=true' in provider
                 and '"org.redmagicworkstation.pixelshare.copy"' in provider, "provider drift")
    return apk.read_bytes()


def stage(dst):
    for path in [HERE / "PixelTest.java", *sorted((HERE / "src").glob("*.java"))]:
        (dst / path.name).write_bytes(path.read_bytes())


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) not in (5, 6):
        sys.exit("test.py FROZEN STOCK_OUT HOST_DEPS SCRATCH [KEEP_UNSIGNED]")
    frozen, stock, deps, scratch = (Path(arg).resolve(strict=True) for arg in sys.argv[1:5])
    scratch = host.private(scratch)
    host.require(not any(scratch.is_relative_to(p) for p in (frozen, stock, deps, HERE.parents[2])),
                 "use dedicated private scratch")
    with TemporaryDirectory(dir=scratch) as folder:
        payload = build(frozen, stock, Path(folder))
    with TemporaryDirectory(dir=scratch) as folder:
        host.require(payload == build(frozen, stock, Path(folder)), "rebuild mismatch")
    print("Identical unsigned APKs", sha256(payload).hexdigest())
    host.run(frozen, deps, scratch, stage, "org.redmagicworkstation.pixelshare.PixelTest")
    if len(sys.argv) == 6:
        host.require(sys.argv[5] == "KEEP_UNSIGNED", "unexpected argument")
        with (scratch / "pixel-share-unsigned.apk").open("xb") as dest:
            os.fchmod(dest.fileno(), 0o600)
            dest.write(payload)
