# SPDX-License-Identifier: Apache-2.0
"""Build one pinned synthetic boot-class-path fixture for the isolated ARM64 guest."""
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
RECEIPT = HERE.parent
ROOT = RECEIPT.parents[1]
DEX = "dec90bc97ee0e3932241cd67ea2130b488c7907ce6d2b8605fadff216a166886"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(path, digest):
    require(sha256(path.read_bytes()).hexdigest() == digest, "review changed " + path.name)
    return path


def build(frozen, out, delivery, scratch):
    require(scratch.is_dir() and scratch.stat().st_uid == os.getuid()
            and not scratch.stat().st_mode & 0o077, "private scratch required")
    for root in (ROOT.parents[1], frozen, out, delivery):
        require(not scratch.is_relative_to(root), "separate scratch required")
    base = out / "soong/.intermediates"
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    java = pin(jdk / "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    javac = pin(jdk / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    r8 = pin(frozen / "prebuilts/r8/r8.jar", "c0bd33d6754d3402a6c4a197c44e3d39de0f6545a9c689d420f2c577e6cc7511")
    sdk = pin(frozen / "prebuilts/sdk/36/public/android.jar",
              "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    system = base / "build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system"
    pin(system / "lib/modules", "9532ae1fdd74dd00a0dc4b51cb7cd2c4a3db2f95732f6e39f23bcd552c12f53b")
    pin(system / "lib/jrt-fs.jar", "a4be90296718af401080e1a2d83d786b144e170d8d8428be70d3ebf0bbe3c7e3")
    framework = pin(base / "frameworks/base/framework-minus-apex/android_common/combined/framework.jar",
                    "91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4")
    identity = run_path(str(pin(ROOT / "services-identity/prepare.py",
        "7639760bce486e7eeff6980e5d18b17f9f18c16c7d76fd1bffd9b471d860bc0c")))
    policy = run_path(str(pin(RECEIPT / "policy.py",
        "2a49dfe4297b624ed2f2ee4838e1b0f00aae22fe09d3adc43a52dab118f8eb15")))
    with TemporaryDirectory(dir=scratch) as directory:
        work = Path(directory)
        env = dict(PATH="/usr/bin:/bin", HOME=directory, TMPDIR=directory, JAVA_HOME=str(jdk.parent), LC_ALL="C.UTF-8")

        def run(*argv):
            subprocess.run(argv, cwd=work, env=env, stdin=subprocess.DEVNULL, timeout=90, check=True)

        bound = ROOT / "sdk-bound-state"
        source = pin(bound / "OwnerSnapshot.java", "d2797ec749f23925e74ba04a645bc152d1c885ed7df7154bd1a9ca8e8411a4e2")
        files = [
            identity["specialize"](source, work / "identity" / source.name, require),
            pin(bound / "OwnerBind.java", "bcddec7196ced35d677f8881fa9425c769db3949e266fe2ee71d549612e5f724"),
            pin(RECEIPT.parent / "EarlyLaunch.java", "882e44f0da5a03d83fcbcebe058ad96a23a0d9df22240062917e3cecbd663a58"),
            pin(RECEIPT / "OwnerObservation.java", "674761350d532b14ac3e230c979f5ca716618e94b688f18cbf487f011ebed37d"),
            pin(RECEIPT / "PreparedLaunch.java", "62e811866844ab7c8d223b877264c94c1cdb167335b3756d3e1abe7b32198155"),
            pin(policy["model"](delivery, work), "6f23f14fb4e79710063a0f3c6a7e25e0488186ed2f30cbb8b431d9e339a85965"),
            work / "Caps.java",
            pin(HERE / "StartupProbe.java", "b67105be563943e4423c5ece8f1dc9fbb67f221ad53064d230794598e17a0f5e"),
        ]
        run(javac, "-proc:none", "--system", system, "-cp", framework, "-sourcepath", "",
            "-J-Xmx512m", "-XDstringConcat=inline", "-source", "17", "-target", "17", "-d", "classes", *files)
        classes = work / "classes"
        with ZipFile(work / "probe.jar", "x") as jar:
            for path in sorted(classes.rglob("*.class")):
                jar.writestr(ZipInfo(str(path.relative_to(classes))), path.read_bytes())
        run(java, "-Xmx512m", "-XX:ActiveProcessorCount=2", "-cp", r8, "com.android.tools.r8.D8",
            "--release", "--min-api", "36", "--lib", sdk, "--classpath", framework,
            "--output", "probe.zip", "probe.jar")
        with ZipFile(work / "probe.zip") as jar:
            require(jar.namelist() == ["classes.dex"], "expected a single DEX")
            data = jar.read("classes.dex")
        digest = sha256(data).hexdigest()
        print("ARM64 startup probe", digest)
        require(digest == DEX, "guest fixture drift")
        with (scratch / "startup.dex").open("xb") as target:
            target.write(data)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("build.py FROZEN STOCK_OUT DELIVERY PRIVATE_SCRATCH")
    os.umask(0o077)
    build(*(Path(v).resolve(strict=True) for v in sys.argv[1:]))
