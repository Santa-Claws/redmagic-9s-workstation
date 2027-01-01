"""Offline API 36 disposable contact trial. Output is optional and always unsigned."""
import argparse
import os
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
BASE = "org.redmagicworkstation.contactpicker"


def pin(root, name, expected):
    path = root / name
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("Unexpected build input " + name)
    return path


def build(frozen, stock, tmp):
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

    sources = sorted((HERE / "src").glob("*.java"))
    run(*compiler, "-source", "8", "-target", "8", "-bootclasspath", f"{sdk}:{core}",
        "-cp", sdk, "-d", "app", *sources)
    dex = tmp / "app.zip"
    run(java, *vm, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
        "--lib", sdk, "--output", dex, *sorted((tmp / "app").rglob("*.class")))
    run(java, *vm, "-cp", r8, "com.android.tools.r8.tracereferences.TraceReferences",
        "--check", "--lib", sdk, "--source", dex)
    shell = tmp / "shell.apk"
    run(aapt, "link", "-I", sdk, "--manifest", HERE / "AndroidManifest.xml", "-o", shell)
    apk = tmp / "trial.apk"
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
            tree.count(b"E: intent-filter ") != 1 or tree.count(b"E: activity ") != 2
            or b"android:testOnly" not in tree or BASE.encode() not in tree or b".PickerActivity" not in tree
            or b".MainActivity" not in tree):
        raise ValueError("Unexpected component or permission")
    return apk.read_bytes()


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("stock_out", type=Path)
    parser.add_argument("--output", type=Path, help="fresh private directory outside the repository")
    args = parser.parse_args()
    if args.output and args.output.resolve().is_relative_to(HERE.parents[2]):
        parser.error("Choose a private directory outside this repository")
    frozen, stock = args.frozen.resolve(), args.stock_out.resolve()
    if args.output and (args.output.exists() or args.output.is_symlink()):
        parser.error("Output directory must be new")
    with TemporaryDirectory() as scratch:
        tmp = Path(scratch).resolve()
        subprocess.run(["/usr/bin/python3", "-IB", HERE / "test.py", frozen], check=True,
                       cwd=tmp, timeout=60, env={"PATH": "/usr/bin:/bin", "HOME": str(tmp),
                       "TMPDIR": str(tmp), "JAVA_TOOL_OPTIONS": "-XX:-UsePerfData -Djava.io.tmpdir=" + str(tmp)})
        payload = build(frozen, stock, tmp)
    with TemporaryDirectory() as scratch:
        if payload != build(frozen, stock, Path(scratch).resolve()):
            raise ValueError("Unsigned rebuild differs")
    print("Identical unsigned builds", sha256(payload).hexdigest())
    if args.output:
        args.output.mkdir(mode=0o700)
        path = args.output / "contact-picker-unsigned.apk"
        with path.open("xb") as dst:
            os.fchmod(dst.fileno(), 0o600)
            dst.write(payload)
