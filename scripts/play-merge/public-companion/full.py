"""Recompile the disabled app's own classes against revision 6. No bundled dependency DEX."""
from argparse import ArgumentParser
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from adapt import adapt, files
from check import aggregate, baseline, check, digest, PACKAGE, pinned, regular
from audit import inventory, report, veridex
from probe import CP
from deps import resolve


def jar(path, *roots):
    seen = set()
    with ZipFile(path, "w") as z:
        for root in roots:
            for name in files(root, "*.class"):
                check(name not in seen, "duplicate class")
                z.writestr(name, (root / name).read_bytes())
                seen.add(name)


def build(frozen, stock, preview, host, companion, work):
    check(inventory(frozen, preview)[0] == 6, "expected revision 6")
    boot, _ = baseline(stock, frozen)
    app = work / "module"
    adapt(preview, app)
    check(aggregate(app, files(app)) == "30f94175157621b4d431e23f43a5b5b87f07bb3f29324b09db8bd2999c91cc68",
          "unexpected adapted source")
    classes = (host / "classes").resolve(strict=True)
    patch = (host / "base").resolve(strict=True)
    check(aggregate(classes, files(classes)) == "0c80aec64d50985dbb6dfac90168532de8470beec6ac5dd196dcc50e0e679940",
          "framework classes changed")
    check(aggregate(patch, files(patch)) == "78717056fb3195790dd9fee90a624be7e09a9d3bcad4d5443b21986f77d2a059",
          "java.base patch changed")
    # AIDL writes the tool and temporary path into its third-line comment.
    # Compile only normalized copies, pinned as a set before either compiler runs.
    gen = work / "generated"
    original = companion / "gen"
    generated = [n for n in files(original, "*.java") if Path(n).name != "R.java" or n == PACKAGE + "/R.java"]
    count = 0
    for n in generated:
        lines = regular(original, n).read_bytes().splitlines(keepends=True)
        if len(lines) > 3 and lines[2].startswith(b" * Using: "):
            lines[2] = b" * Using: (host invocation)\n"
            count += 1
        (gen / n).parent.mkdir(parents=True, exist_ok=True)
        (gen / n).write_bytes(b"".join(lines))
    check(count == 10 and aggregate(gen, generated) ==
          "7171b549099d4059a27e8811aa9a9a1d546c0c8652671fcc8e03948c5b8b400e",
          "generated AIDL, flags or resource sources changed")
    safe = frozen / "packages/modules/AppSearch/framework/java/android/app/appsearch/safeparcel"
    parcel = sorted(p.name for p in safe.glob("*.java"))
    check(aggregate(safe, parcel) == "6bd3514c042463e0e8731d76d4e6fde8c23848c126b8c4932bfddaf1ae169f09",
          "safeparcel changed")
    base = stock / "soong/.intermediates"
    system = base / "libcore/core-all-system-modules/android_common/system"
    pinned(system, "lib/modules", "e887a8f9a749744c35d1db23b8f06f73071a40da4550a48e1c4af7894bbbd81b")
    deps = [p for p in resolve(base) if p.suffix == ".jar"]
    check(aggregate(base, [str(p.relative_to(base)) for p in deps]) ==
          "f8528c2249b27fcb6144c704cc28e1cdaaa2b2fc90161e9c5c98751e731866ad", "dependency jars changed")
    framework = [pinned(base, path, pin) for path, pin in CP.items()]
    annotation = pinned(frozen, "prebuilts/sdk/current/androidx/m2repository/androidx/annotation/"
                        "annotation-jvm/1.11.0-alpha01/annotation-jvm-1.11.0-alpha01.jar",
                        "0ede7cf06eb15210786f0dedd2a436906ec70f320749ccc12ffdbdfd342852b8")
    processor = pinned(base, "packages/modules/AppSearch/safeparcel-processor/safeparcel-annotation-processor/"
                       "linux_glibc_common/withres/safeparcel-annotation-processor.jar",
                       "5a412f72dd96a1fa83b94049791f812b270d88a8d8bca2e0b9546fd2a4c56028")
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86"
    java = pinned(jdk, "bin/java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    javac = pinned(jdk, "bin/javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    kotlin = frozen / "external/kotlinc"
    kotlinc = pinned(kotlin, "bin/kotlinc", "64d62a197fbec5f32f77c6724cce33ead4034b2ec3f873c056cde19fe00f324e")
    plugin = pinned(kotlin, "lib/kotlinx-serialization-compiler-plugin.jar",
                    "659dc601a79d64be368035a2936e12f327de49d0f16c42e52d2e1ec09dd27943")
    stdlib = pinned(kotlin, "lib/kotlin-stdlib.jar",
                    "65d12d85a3b865c160db9147851712a64b10dadd68b22eea22a95bf8a8670dca")
    tools = stock / "host/linux-x86/framework"
    c2 = pinned(tools, "class2nonsdklist.jar", "ddc655d44dfedd51f940d5d9ca6fa4bec11f99107cf59a504de3c733b96a7bbd")
    jarjar = pinned(tools, "jarjar.jar", "e66d49ed38d39cb2f0ea74435b4d0250b79a807e68fb1d5960a37c5b3f1a6853")
    d8 = pinned(tools, "d8.jar", "a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc")
    env = {"PATH": "/usr/bin:/bin", "JAVA_HOME": str(jdk), "TMPDIR": str(work),
           "HOME": str(work), "LC_ALL": "C.UTF-8"}
    opts = dict(cwd=app, env=env, check=True)
    vm = ["-XX:ActiveProcessorCount=4", "-XX:-UsePerfData", "-Djava.io.tmpdir=" + str(work)]
    j = [java, "-Xmx512m", *vm]
    jar(app / "core.jar", classes)
    with (app / "members.txt").open("wb") as stream:
        run([*j, "-jar", c2, "-m", "core.jar"], stdout=stream, **opts)
    members = report(app, "members.txt", "6c4d3c9cd8aca1ddc620c724a353b6789b921fd8e0b441d207078f1ced7378d6")
    cp = ":".join(map(str, [classes, *framework, annotation, *deps]))
    java_src = [*(Path("src") / n for n in files(app / "src", "*.java")), *(gen / n for n in generated), *(safe / n for n in parcel)]
    kotlin_src = [Path("src") / n for n in files(app / "src", "*.kt")]
    run([kotlinc, "-J-Xmx900m", *["-J" + a for a in vm], "-jvm-target", "17", "-Xplugin=" + str(plugin),
         "-cp", cp, "-d", "kotlin-out", *kotlin_src, *java_src], **opts)
    run([javac, "-J-Xmx768m", *["-J" + a for a in vm], "-source", "17", "-target", "17",
         "-XDstringConcat=inline", "--system", system, "--patch-module", "java.base=" + str(patch),
         "-cp", f"kotlin-out:{stdlib}:{cp}", "-processorpath", processor,
         "-processor", "android.app.appsearch.safeparcel.SafeParcelProcessor", "-s", "creators",
         "-d", "classes", *java_src], **opts)
    jar(app / "companion.jar", app / "classes", app / "kotlin-out")
    run([*j, "-jar", jarjar, "process", "jarjar-rules.txt", "companion.jar", "relocated.jar"], **opts)
    with ZipFile(app / "relocated.jar") as z:
        names = {n for n in z.namelist() if n.endswith(".class")}
        check(len(names) == 200 and "com/google/android/gms/location/LocationRequestCreator.class" in names,
              "unexpected class set")
        for name in ("StorePrompt", "RoleKt", "BinderGms2Gca", "BinderClientOfGmsCore2Gca", "RpcProvider",
                     "PublicApis", "safeparcel/SafeParcelable", "NavRoute$PlayServicesConfig$$serializer"):
            check(f"{PACKAGE}/{name}.class" in names, "missing " + name)
    run([*j, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
         "--output", "compat.zip", "relocated.jar"], **opts)
    dex = app / "compat.zip"
    print(len(kotlin_src), "Kotlin and", len(java_src), "Java inputs,", len(names), "classes", digest(dex))
    data = veridex(frozen, stock, boot, dex, "637deefe17b718ab1869e56d8b495a8e374ee7285f3c2c65a4e78e3fc6b330b0",
                   "412dbfed46bb11c4e99f6294ecb47e994cdb69dbdd706c1a520c8b657ad0e026")
    from classify import classify
    classify(frozen, stock, dex, members, data)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "preview", "host", "companion"):
        parser.add_argument(name, type=Path)
    args = [p.resolve(strict=True) for p in vars(parser.parse_args()).values()]
    with TemporaryDirectory(prefix="companion-rebuild-") as tmp:
        check(all(":" not in str(p) for p in [*args, tmp]), "classpath separator in path")
        build(*args, Path(tmp).resolve())
