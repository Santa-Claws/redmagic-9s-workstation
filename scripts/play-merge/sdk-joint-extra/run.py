"""Compile remaining Android framework deltas against a completed sdk-joint build."""
from hashlib import sha256
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sdk-joint"))
from overlay import verify, check

JOINT = "873bbfe1a7f928e6ee1844ea5ad1e73e5c77add6f533e36e8e5f077d576489d3"
STOCK = "aa3794f6a4089db91f18411c7a4e2e0c0862f191f9e3659a5981cbc55144c960"
MODULES = "9532ae1fdd74dd00a0dc4b51cb7cd2c4a3db2f95732f6e39f23bcd552c12f53b"


def contract(tests, tmp):
    # Only the changed call sites and their types. No JUnit, Android runtime or test doubles.
    settings = tests["PackageManagerSettingsTests"].read_text()
    apps = tests["AppsFilterImplTest"].read_text()
    def extract(source, pattern, count=1):
        matches = re.findall(pattern, source, re.S)
        check(len(matches) == count, pattern)
        return "\n".join(matches)
    path = tmp / "Contracts.java"
    path.write_text("""package com.android.server.pm;
import android.content.pm.GosPackageState;
import android.content.pm.PackageManager;
import android.util.ArraySet;
import com.android.server.pm.pkg.PackageUserState;
import com.android.server.pm.pkg.PackageUserStateInternal;
import java.util.HexFormat;
import java.util.Objects;
class Contracts {
    """ + extract(settings, r"private static GosPackageState createTestGosPackageState\(\).*?\n    }") + """
    boolean check(PackageSetting origPkgSetting01, AppsFilterImpl appsFilter, int hasProviderAppId,
            int queriesProviderAppId, int callingUid, PackageSetting target,
            PackageUserStateInternal origPus, PackageUserStateInternal testPus,
            PackageUserState userState, PackageUserState oldUserState) {
        """ + extract(settings, r"origPkgSetting01\.setUserState\([^;]+createTestGosPackageState\(\)[^;]+;") + """
        """ + extract(apps, r"appsFilter\.grantImplicitAccess2\([^;]+;", 4) + """
        return Objects.equals(origPus.getGosPackageState(), createTestGosPackageState())
                && Objects.equals(testPus.getGosPackageState(), createTestGosPackageState())
                """ + extract(settings, r"&& Objects.equals\(userState.getGosPackageState\(\), oldUserState.getGosPackageState\(\)\)") + """;
    }
}
""")
    return path


def main(frozen, out, build, tmp):
    tree = build / "tree"
    verify(tree, 169, JOINT)
    root = tree / "frameworks/base"
    shipped = sorted(p.relative_to(tree) for sub in ("apex", "media", "telephony")
                     for p in (root / sub).rglob("*.java"))
    tests = {p.stem: p for p in (root / "services/tests").rglob("*") if p.is_file()}
    check(len(shipped) == 6 and len(tests) == 3, "unexpected inputs")
    stock = sorted(shipped + [p.relative_to(tree) for p in tests.values()])
    hashes = "".join(sha256((frozen / p).read_bytes()).hexdigest() + "\n" for p in stock)
    check(sha256(hashes.encode()).hexdigest() == STOCK, "unexpected baseline")
    base = out / "soong/.intermediates"
    system = base / "build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system"
    check(sha256((system / "lib/modules").read_bytes()).hexdigest() == MODULES, "wrong core APIs")
    fw = base / "frameworks/base"
    jars = [fw / "framework-minus-apex/android_common/combined/framework.jar",
            fw / "framework/android_common/turbine-combined/framework.jar",
            frozen / "prebuilts/sdk/current/androidx/m2repository/androidx/annotation/annotation-jvm/1.11.0-alpha01/annotation-jvm-1.11.0-alpha01.jar",
            frozen / "external/kotlinc/lib/kotlin-stdlib.jar"]
    classes = build / "classes"
    server = build / "server"
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"

    def run(tool, *args):
        return subprocess.run([jdk / tool, "-J-Xmx512m", "-J-XX:ActiveProcessorCount=4",
                               "-J-Djava.io.tmpdir=" + str(tmp), *args], check=True,
                              cwd=tmp, stdout=subprocess.PIPE, text=True,
                              env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "TMPDIR": str(tmp)}).stdout

    def compile_set(dest, sources, extra):
        run("javac", "-XDstringConcat=inline", "-proc:none", "-source", "17", "-target", "17",
            "--system", system, "--patch-module", "java.base=" + str(build / "base"),
            "-sourcepath", "", "-cp", os.pathsep.join(map(str, extra + jars)), "-d", dest, *sources)

    gate = run("javap", "-private", "-c", classes / "android/app/compat/gms/GmsCompat.class")
    for field in ("isGmsCompatEnabled:Z", "curPackageId:I"):
        check("Field " + field in gate and not re.search(r"putstatic.*Field " + field, gate),
              "gate field changed " + field)
    check("static {};" not in gate, "new compatibility class initializer")
    results = []
    for source, dest, extra in [(frozen, tmp / "stock", []), (tree, tmp / "joint", [classes])]:
        compile_set(dest, [source / p for p in shipped], extra)
        files = sorted(dest.rglob("*.class"))
        api = run("javap", "-package", "-s", *files)
        bytecode = run("javap", "-private", "-c", *files)
        blocks = re.findall(r"^  static \{\};\n.*?(?=^  \S|^})", bytecode, re.M | re.S)
        check(len(blocks) == bytecode.count("static {};") > 0, "initializer extraction")
        results.append(([p.relative_to(dest) for p in files], api, re.sub(r"#\d+", "#", str(blocks))))
    check(results[0] == results[1], "class, non-private signature or static initializer change")
    check("PackageUtils.filterNonSystemPackages" in bytecode, "review location filter again")
    print(f"6 sources each, {len(files)} matching classes and non-private descriptors, "
          f"{len(blocks)} matching static initializers. Location filter is unconditional.")
    compile_set(tmp / "calls", [contract(tests, tmp)],
                [server, classes, fw / "services/core/services.core.unboosted/android_common/combined/services.core.unboosted.jar"])
    pkg = run("javap", "-private", classes / "com/android/internal/pm/parsing/pkg/PackageImpl.class")
    kotlin = tests["AndroidPackageTest"].read_text()
    for name in ("initPackageParsingHooks", "getPackageParsingHooks", "setPackageExt", "ext"):
        check('"' + name + '"' in kotlin and " " + name + "(" in pkg, "stale method exclusion")
    print("Two Java test call-site contracts compiled, four Kotlin exclusion names resolved. No tests run on Android.")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit("run.py FROZEN OUT JOINT_BUILD PRIVATE_SCRATCH")
    frozen, out, build, scratch = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    check(scratch.stat().st_uid == os.getuid() and scratch.stat().st_mode & 0o077 == 0, "use private scratch")
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        main(frozen, out, build, Path(directory))
