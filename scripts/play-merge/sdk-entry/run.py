"""Compare an erased v179 startup call against the pinned Soong ActivityThread shard."""
from argparse import ArgumentParser
from pathlib import Path
import os
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / d) for d in ("sdk-foundation", "hidden-check")]
import startup
from dictionary import check, require, replace
from probe import CP

ACTIVITY = "frameworks/base/core/java/android/app/ActivityThread.java"
PIN = "394e70067e4b4b675f7d38f924137837cf01daf062422217084b495e0efbec7a"
PKG = "com/android/internal/gmscompat/"
CLIENT = "android/app/StartupClient.class"
HOOK = PKG + "StartupEntry.class"
# Reuse the two preceding comment lines to preserve every line number.
SITE = """            // If the app is being launched for full backup or restore, bring it up in
            // a restricted environment with the base application class.
            app = data.info.makeApplicationInner(data.restrictedBackupMode, null);"""
CALL = """            if (false) StartupClient.beforeApplication(
                    data, appContext);
            app = data.info.makeApplicationInner(data.restrictedBackupMode, null);"""


def files(directory):
    return {str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob("*.class")}


def compare(frozen, stock, root):
    pre = frozen / "prebuilts"
    jdk = pre / "jdk/jdk21/linux-x86/bin"
    java = require(jdk / "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    javap = require(jdk / "javap", "1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf")
    d8 = require(pre / "r8/r8.jar", "c0bd33d6754d3402a6c4a197c44e3d39de0f6545a9c689d420f2c577e6cc7511")
    base = stock / "soong/.intermediates"
    system = base / "build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system"
    require(system / "lib/modules", "9532ae1fdd74dd00a0dc4b51cb7cd2c4a3db2f95732f6e39f23bcd552c12f53b")
    require(system / "lib/jrt-fs.jar", "a4be90296718af401080e1a2d83d786b144e170d8d8428be70d3ebf0bbe3c7e3")
    jars = [require(base / name, pin) for name, pin in CP.items()]
    shard = require(base / "frameworks/base/framework-minus-apex/android_common/javac/framework.jar1",
                    "dc581b31433e857d843169bc3dbd2c726d40feda0d52617063ca01cafcbf08f7")
    with ZipFile(shard) as jar:
        expected = {n: jar.read(n) for n in jar.namelist() if n.endswith(".class")
                    and n[:-6].partition("$")[0] == "android/app/ActivityThread"}
    check(len(expected) == 34, "unexpected Soong family")
    opts = dict(cwd=root, timeout=90, check=True, env=dict(HOME=str(root), TMPDIR=str(root),
                PATH="/usr/bin:/bin", LC_ALL="C.UTF-8"))
    cc = [jdk / "javac", "-J-Xmx512m", "-J-XX:ActiveProcessorCount=2", "--system", system,
          "-proc:none", "-XDstringConcat=inline", "-source", "21", "-target", "21", "-sourcepath", "",
          "-cp", os.pathsep.join(map(str, jars))]
    source = require(frozen / ACTIVITY, PIN)
    patched = startup.write(root / "ActivityThread.java", replace(source.read_text(), SITE, CALL))
    template = require(HERE / "StartupEntry.java.in",
                       "19b7ee1e67bc8b343185bdd1c0b3bdfcb251d5116e997b9b45b2ff6994d33ca3")
    bridge = startup.write(root / "StartupEntry.java", template.read_text())
    gate = require(HERE / "StartupClient.java.in",
                   "5dcd48e546e26b0b7b92821e90000df8526f9745936789254ac29c3c76f49d33")
    client = startup.write(root / "StartupClient.java", gate.read_text())
    run([*cc, "-d", "reference", source], **opts)
    run([*cc, "-d", "candidate", patched, client, bridge, root / "inputs/Caps.java",
         *sorted((root / "gen").rglob("*.java"))], **opts)
    current = files(root / "candidate")
    additions = set(files(root / "platform-classes")) | {HOOK}
    check(len(additions) == 23 and all(n.startswith(PKG) for n in additions), "unexpected contracts")
    additions.add(CLIENT)
    with ZipFile(jars[0]) as jar:
        check(additions.isdisjoint(jar.namelist()), "stock class collision")
    check(set(current) == set(expected) | additions, "unexpected generated classes")
    check(files(root / "reference") == expected == {n: current[n] for n in expected},
          "ActivityThread class bytes differ")
    check(all(PKG.encode() not in current[n] and CLIENT[:-6].encode() not in current[n]
              for n in expected), "hook referenced")
    for cls in (HOOK, CLIENT):
        dump = run([javap, "-p", "-c", root / "candidate" / cls], **opts, stdout=-1, text=True).stdout
        check(dump.split(" void beforeApplication(")[-1].split("Code:")[-1].strip().split()
              == ["0:", "return", "}"] and dump.count(" void beforeApplication(") == 1,
              "startup body callable")
    check(all(name not in current[CLIENT] for name in (
        b"getPackageInfo", b"getPackagesForUid", b"myUid", b"myProcessName", PKG.encode())),
        "active package or process lookup")
    print("PASS 34 ActivityThread classes identical to stock javac shard. Both entries return only.")

    # Test classpath only. ApplicationInfo's constructor reads a native uptime clock.
    clock = startup.write(root / "SystemClock.java",
                          "package android.os; public final class SystemClock {"
                          "public static long uptimeMillis() {return 1;} }")
    tests = startup.write(root / "Checks.java", (HERE / "Checks.java.in").read_text())
    path = os.pathsep.join(map(str, [root / "candidate", jars[0]]))
    run([jdk / "javac", "-J-Xmx256m", "-proc:none", "-sourcepath", "", "-cp", path,
         "-d", "tests", tests, clock], **opts)
    run([java, "-Xmx256m", "-cp", "tests" + os.pathsep + path, "android.app.Checks"], **opts)

    # Ensure javac checks the contract inside the discarded branch.
    broken = startup.write(root / "negative/StartupEntry.java",
                           replace(bridge.read_text(), "endpoint.connect(", "endpoint.missingConnect("))
    bad = run([*cc[:-1], cc[-1] + os.pathsep + str(root / "candidate"), "-d", "negative", broken],
              **{**opts, "check": False}, stderr=-1)
    check(bad.returncode == 1 and b"cannot find symbol" in bad.stderr and b"missingConnect" in bad.stderr,
          "invalid call did not trigger the expected compiler error")
    print("PASS javac rejected an unknown method inside the disabled branch.")

    def dex(label, names):
        output = root / f"{label}-{len(names)}.zip"
        run([java, "-Xmx512m", "-XX:ActiveProcessorCount=2", "-cp", d8, "com.android.tools.r8.D8",
             "--release", "--min-api", "36", "--lib", pre / "sdk/36/public/android.jar", "--output", output,
             *(root / label / name for name in sorted(names))], **opts)
        with ZipFile(output) as archive:
            check(archive.namelist() == ["classes.dex"], "unexpected D8 output")
            return archive.read("classes.dex")

    ref = dex("reference", expected)
    check(ref.startswith(b"dex\n") and PKG.encode() not in ref and dex("candidate", expected) == ref,
          "isolated ActivityThread DEX changed")
    print(f"PASS isolated ActivityThread D8 output identical ({len(ref)} bytes).")
    joined = dex("candidate", current)
    check(all(("L" + n[:-6] + ";").encode() in joined for n in additions), "missing DEX descriptor")
    print("PASS D8 accepted the 58-class slice including contracts and bridge.")


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "joint", "host", "catalog", "cache", "scratch"):
        cli.add_argument(name, type=Path)
    *inputs, scratch = [p.resolve(strict=True) for p in vars(cli.parse_args()).values()]
    if (scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077
            or any(scratch.is_relative_to(p) for p in [*inputs, HERE.parents[2]])
            or any(os.pathsep in str(p) for p in [*inputs, scratch])):
        cli.error("use private external scratch and paths without classpath separators")
    with TemporaryDirectory(dir=scratch) as root:
        startup.build(*inputs, Path(root))
        compare(*inputs[:2], Path(root))


if __name__ == "__main__":
    main()
