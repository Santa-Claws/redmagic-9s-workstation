"""Compile the disposable client adapter with the v179 SDK contracts. No APK or keys."""
from argparse import ArgumentParser
import os
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "sdk-foundation"
sys.path.insert(0, str(SOURCE))
import startup
import peer
from dictionary import check, require


def test(frozen, stock, root):
    pre = frozen / "prebuilts"
    jdk = pre / "jdk/jdk21/linux-x86/bin"
    sdk = require(pre / "sdk/36/public/android.jar",
                  "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    r8 = require(pre / "r8/r8.jar", "c0bd33d6754d3402a6c4a197c44e3d39de0f6545a9c689d420f2c577e6cc7511")
    impl = require(stock / "soong/.intermediates/frameworks/base/framework-minus-apex/android_common/combined/framework.jar",
                   "91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4")

    def invoke(*args):
        return run(args, cwd=root, timeout=90, check=True, stdout=-1, text=True,
                   env=dict(PATH="/usr/bin:/bin", HOME=str(root), TMPDIR=str(root), LC_ALL="C.UTF-8",
                            JAVA_TOOL_OPTIONS="-Xmx384m -XX:ActiveProcessorCount=2")).stdout

    cc = [jdk / "javac", "--release", "17", "-proc:none", "-sourcepath", ""]
    # Dummy public digest for compilation only. Never consume actual keys.
    identity = startup.write(root / "Peer.java", peer.source(peer.CLIENT, ["00" * 32], True))
    invoke(*cc, "-cp", sdk, "-d", "client", identity, HERE / "StartupLink.java",
           SOURCE / "fixture/Verify.java", SOURCE / "fixture/Run.java", root / "inputs/Caps.java",
           *sorted((root / "caller").rglob("*.java")))
    path = "client/" + peer.CLIENT.replace(".", "/") + "/StartupLink"
    code = invoke(jdk / "javap", "-p", "-c", path + ".class")
    entry = code.split(" boolean measure(android.content.Context);")[1].split("static boolean trial(")[0]
    check(entry.split() == ["Code:", "0:", "iconst_0", "1:", "ireturn"], "active default")
    check(startup.DESCRIPTOR.encode() in (root / (path + "$AndroidAttempt.class")).read_bytes(),
          "missing v179 descriptor")
    vm = [jdk / "java", "-cp", r8]
    invoke(*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
           "--output", "client.zip", *sorted((root / "client").rglob("*.class")))
    invoke(*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check", "--lib", sdk,
           "--source", "client.zip")
    print("PASS SDK 36 caller, disabled entry, D8 and reference checks.")
    clock = startup.write(root / "SystemClock.java",
                          "package android.os; public final class SystemClock {"
                          "public static long uptimeMillis() {return 1;} }")
    cp = "client" + os.pathsep + str(impl)
    invoke(*cc, "-cp", cp, "-d", "tests", HERE / "Checks.java", clock)
    print(invoke(jdk / "java", "-cp", "tests" + os.pathsep + cp, peer.CLIENT + ".Checks"), end="")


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
    with TemporaryDirectory(dir=scratch) as tmp:
        startup.build(*inputs, Path(tmp))
        test(*inputs[:2], Path(tmp))


if __name__ == "__main__":
    main()
