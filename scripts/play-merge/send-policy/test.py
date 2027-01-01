"""Host checks only. No APK or product outputs."""
from argparse import ArgumentParser
from pathlib import Path
import os
import runpy
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
p = runpy.run_path(str(HERE / "policy.py"))


def check(ok):
    if not ok:
        raise ValueError("Test failure")


def run(tree, frozen, intermediates):
    before = p["read"](tree, frozen)
    after = p["transform"](before)
    check(before == p["read"](tree, frozen))
    check({n for n in before if before[n] != after[n]} == {p["APP"], p["SERVICE"], p["MANIFEST"]})
    for changed in [after] + [dict(before, **{k: v+b" "}) for k, v in before.items()]:
        try:
            p["transform"](changed)
        except ValueError:
            continue
        raise ValueError("Input drift accepted")
    app = after[p["APP"]].decode()
    service = after[p["SERVICE"]].decode()
    check(app.index("!TiroSender.eligible(") < app.index("if (packageNames.size == 1 && hasMissingPackage)"))
    check(service.index("!TiroSender.eligible(") < service.index("if (isSinglePermissionGranted("))
    check(service.count("permissionName == TiroSender.SEND") == 3)
    print("Transform passed. Five drift cases and repeat rejected.", flush=True)
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86"
    kotlin = frozen / "external/kotlinc"
    env = dict(os.environ, JAVA_HOME=str(jdk))
    cp = [
        "framework-minus-apex/android_common/combined/framework.jar",
        "services/core/services.core/android_common/turbine-combined/services.core.jar",
        "services/permission/services.permission-pre-jarjar/android_common/kotlin/services.permission-pre-jarjar.jar",
    ]
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        sender = app[app.index("internal object TiroSender {"):]
        def write(name, content):
            (work / name).write_text(content)
        def compile_files(*args):
            subprocess.run([kotlin / "bin/kotlinc", "-J-Xmx2g", "-jvm-target", "21", *args],
                           cwd=work, env=env, check=True)
        if intermediates:
            # Compile every Kotlin source in the frozen permission service, substituting
            # just the two transformed files. No previously compiled permission module.
            int_root = intermediates.parents[1]
            rsp = intermediates / Path(cp[2]).parents[1] / "kotlinc/classpath.rsp"
            jars = [intermediates / n for n in cp[:2]]
            for entry in rsp.read_text().split():
                rel = Path(entry).relative_to("out/soong/.intermediates")
                jar = (int_root / rel).resolve(strict=True)
                check(jar.is_relative_to(int_root) and jar.is_file() and jar.suffix == ".jar")
                check("services.permission-pre-jarjar" not in jar.parts)
                jars.append(jar)
            files = []
            source = frozen / "frameworks/base/services/permission/java"
            for path in sorted(source.rglob("*.kt")):
                key = path.relative_to(frozen).as_posix()
                if key in (p["APP"], p["SERVICE"]):
                    path = work / path.name
                    path.write_bytes(after[key])
                files.append(path)
            compile_files("-Xjvm-default=all", "-no-stdlib", "-no-reflect", "-no-jdk",
                          "-Xno-call-assertions", "-Xno-param-assertions", "-Xno-receiver-assertions",
                          "-cp", os.pathsep.join(map(str, jars)), "-d", "services", *files)
            classes = work / "services/com/android/server/permission/access/permission"
            for name in ("AppIdPermissionPolicy", "PermissionService", "TiroSender"):
                check((classes / (name + ".class")).stat().st_size > 0)
            count = sum(1 for _ in (work / "services").rglob("*.class"))
            print(f"Permission module compiled {len(files)} sources into {count} classes.", flush=True)
            write("Typecheck.kt", """package com.android.server.permission.access.permission
import com.android.server.permission.access.GetStateScope
import com.android.server.pm.pkg.PackageState
""" + sender)
            compile_files("-cp", os.pathsep.join(str(intermediates / n) for n in cp),
                          "Typecheck.kt", "-d", "types")
            print("Helper typechecked against local framework and services jars.", flush=True)
        write("Sender.kt", sender)
        write("Digests.kt", """package android.util
object PackageUtils { fun computeSha256Digest(bytes: ByteArray) = String(bytes).uppercase() }
""")
        write("Levels.kt", """package android.content.pm
object PermissionInfo { const val PROTECTION_NORMAL = 0; const val PROTECTION_SIGNATURE = 2; const val PROTECTION_FLAG_PRIVILEGED = 16 }
""")
        write("Process.kt", """package android.os
object Process { const val FIRST_APPLICATION_UID = 10000; const val LAST_APPLICATION_UID = 19999 }
""")
        compile_files("Sender.kt", "Digests.kt", "Levels.kt", "Process.kt", HERE / "Fixture.kt",
                      "-d", "tests")
        subprocess.run([jdk / "bin/java", "-Xmx256m", "-cp", "tests" + os.pathsep +
                        str(kotlin / "lib/kotlin-stdlib.jar"), "FixtureKt"], cwd=work, check=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("--base-intermediates", type=Path)
    args = parser.parse_args()
    run(args.tree.resolve(), args.frozen.resolve(),
        args.base_intermediates.resolve() if args.base_intermediates else None)
