"""Test caps-only metadata for the disabled observer experiment."""
from argparse import ArgumentParser
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "public-observer"), str(HERE.parent / "sdk-bridge"), str(HERE.parent / "sdk-parcels"), str(HERE)]
from run import build as observer
from generate import CORE, G, PACKAGE, regular, files, check
from full import CP, jar, resolve
from check import absent_types, baseline, FLAGS, inspect
from audit import veridex
from wire import compile_wire, NAMES, LOCAL
from retire import stage, companion
from metadata import framework, metadata_ipc, app, fixture


def build(frozen, stock, host, ref, work):
    # Reuse the authenticated tools and inputs immediately after observer() in this
    # private temporary directory. Never accept prebuilt observer intermediates.
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86"
    kotlin = frozen / "external/kotlinc"
    stdlib = kotlin / "lib/kotlin-stdlib.jar"
    plugin = kotlin / "lib/kotlinx-serialization-compiler-plugin.jar"
    sdk = frozen / "prebuilts/sdk/36/public/android.jar"
    base = stock / "soong/.intermediates"
    tools = stock / "host/linux-x86"
    vm = ["-XX:ActiveProcessorCount=4", "-XX:-UsePerfData", "-Djava.io.tmpdir=" + str(work)]
    j = [jdk / "bin/java", "-Xmx512m", *vm]
    cc = [jdk / "bin/javac", "-J-Xmx768m", *["-J" + v for v in vm]]
    kc = [kotlin / "bin/kotlinc", "-J-Xmx900m", *["-J" + v for v in vm], "-jvm-target", "17"]
    options = dict(cwd=work, check=True, env={"JAVA_HOME": str(jdk), "TMPDIR": str(work),
                   "HOME": str(work), "PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8"})
    core = host / "overlay/tree" / CORE
    fw = stage(core, ref / "observer", work)
    empty = work / "empty"
    empty.mkdir()
    aidl, pre = tools / "bin/aidl", stock / "soong/framework.aidl"
    compile_wire(fw, empty, work, aidl, pre, sdk, cc, options)
    src = companion(ref / "observer", work)
    app(src)
    changes = framework(fw)
    ipc = metadata_ipc(fw, work, aidl, pre, options)
    run([*cc, "-source", "8", "-target", "8", "-bootclasspath", sdk,
         "-proc:none", "-cp", sdk, "-d", "sdk-client", *ipc,
         src / PACKAGE / "Caps.java",
         src / PACKAGE / "AssetCaps.java"], **options)
    print("All five metadata interfaces and the profile reader compiled with only SDK 36")
    fixture(fw, work, cc, j, options)
    sysargs = ["-source", "17", "-target", "17", "-XDstringConcat=inline",
               "--system", base / "libcore/core-all-system-modules/android_common/system",
               "--patch-module", "java.base=" + str(host / "base")]
    platform_cp = ":".join(map(str, [ref / "bridge", host / "classes", *(base / n for n in CP)]))
    run([*cc, *sysargs, "-proc:none", "-d", "framework-out", "-cp", platform_cp,
         *sorted((work / "metadata-fw").rglob("*.java")), fw / G / "GmcBinderDefs.java",
         fw / G / "BinderUseReply.java", fw / G / "GmsHooks.java", *changes], **options)
    policy = regular(host / "overlay/tree" / CORE, "android/app/compat/gms/GmsCompat.java").read_text()
    for signature in ("int packageId, String packageName, boolean isPrivileged",
                      "@NonNull String packageName, int userId, boolean matchDisabledApp"):
        check("boolean isEnabledFor(" + signature + ") {\n        return false;\n    }" in policy,
              "disabled-only experiment")
    safe = frozen / "packages/modules/AppSearch/framework/java/android/app/appsearch/safeparcel"
    annotation = frozen / ("prebuilts/sdk/current/androidx/m2repository/androidx/annotation/"
                           "annotation-jvm/1.11.0-alpha01/annotation-jvm-1.11.0-alpha01.jar")
    processor = base / ("packages/modules/AppSearch/safeparcel-processor/safeparcel-annotation-processor/"
                        "linux_glibc_common/withres/safeparcel-annotation-processor.jar")
    deps = [p for p in resolve(base) if p.suffix == ".jar"]
    cp = ":".join(map(str, [work / "framework-out", platform_cp, annotation, *deps]))
    java = [*ipc, *(src / n for n in files(src, "*.java")),
            *sorted((ref / "generated").rglob("*.java")), *sorted(safe.glob("*.java"))]
    run([*kc, "-Xplugin=" + str(plugin), "-cp", cp, "-d", "kt",
         *(src / n for n in files(src, "*.kt")), *java], **options)
    run([*cc, *sysargs,
         "-cp", f"kt:{stdlib}:{cp}", "-processorpath", processor,
         "-processor", "android.app.appsearch.safeparcel.SafeParcelProcessor", "-s", "creators",
         "-d", "java", *java], **options)
    jar(work / "app.jar", work / "java", work / "kt")
    run([*j, "-jar", tools / "framework/jarjar.jar", "process",
         ref / "observer/module/jarjar-rules.txt", "app.jar", "relocated.jar"], **options)
    with ZipFile(work / "relocated.jar") as z:
        check(not any(token in z.read(n) for n in z.namelist()
                      for token in (b"android/os/BinderDef", b"dalvik/system/DexClassLoader")),
              "retired loader reference")
        for n in NAMES:
            for kind in ("", "$Stub", "$Stub$Proxy"):
                check(LOCAL + "/" + n + kind + ".class" in z.namelist(), "missing local " + n)
        check(not any(n.startswith(G + "/") for n in z.namelist()), "platform class bundled")
    run([*j, "-cp", tools / "framework/d8.jar", "com.android.tools.r8.D8", "--release",
         "--min-api", "36", "--output", "compat.zip", "relocated.jar"], **options)
    with ZipFile(sdk) as z:
        before, after = [absent_types(d / "compat.zip", set(z.namelist())) for d in (ref, work)]
    print("Removed:", *sorted(before - after), sep="\n")
    print("Remaining:", *sorted(after), sep="\n")
    removed = {"Landroid/app/compat/gms/GmsUtils;", "Landroid/os/BinderDef;"}
    removed.update({"L" + G + "/" + n + ";" for n in ("GmsCompatConfig", "StubDef", "flags/GmsFlag")})
    for name in NAMES:
        suffix = "$Stub" if name in ("IClientOfGmsCore2Gca", "IGms2Gca") else ""
        removed.add("L" + G + "/" + name + suffix + ";")
    check(len(before) == 16 and after < before and before - after == removed, "unexpected type inventory")
    boot, _ = baseline(stock, frozen)
    data = veridex(frozen, stock, boot, work / "compat.zip",
                   "3949c2bb7989d1db5369d071eaa72449dbf943f865193bd3974754b6f8bf292b",
                   "1b8df9f09c46f573bc576c571952bcaa31e674d8c97e5857b72ddc1e592fa3ca")
    with regular(stock, FLAGS).open() as stream:
        public = {s.partition(",")[0] for s in stream if "public-api" in s.strip().split(",")[1:]}
    inspect(data, public)
    check(data.count(": Linking sdk,") == 402 and data.count(": Linking invalid ") == 184,
          "changed link inventory")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "host", "companion"):
        parser.add_argument(name, type=Path)
    args = [p.resolve(strict=True) for p in vars(parser.parse_args()).values()]
    with TemporaryDirectory(prefix="sdk-config-") as tmp:
        check(all(":" not in str(p) for p in [*args, tmp]), "classpath separator in path")
        root = Path(tmp).resolve()
        ref, work = root / "observer-reference", root / "candidate"
        ref.mkdir()
        work.mkdir()
        observer(*args, ref)
        build(*args[:3], ref, work)
