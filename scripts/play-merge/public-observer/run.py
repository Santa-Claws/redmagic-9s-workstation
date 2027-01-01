"""Compile the disabled observer experiment and execute synthetic lifecycle checks."""
from argparse import ArgumentParser
from pathlib import Path
import sys
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate import check, aggregate, regular, generate, files, CORE, G, PACKAGE, HERE
from full import CP, inventory, jar, pinned, resolve
from check import absent_types, baseline, FLAGS, inspect
from audit import veridex


def build(frozen, stock, host, companion, work, revision=6):
    preview = host / "overlay"
    check(inventory(frozen, preview)[0] == revision, "unexpected disabled framework revision")
    generate(preview, work / "observer", revision)
    app = work / "observer/module"
    fw = work / "observer/framework"
    core = preview / "tree" / CORE
    classes = host / "classes"
    patch = host / "base"
    check(aggregate(classes, files(classes)) == {
        6: "0c80aec64d50985dbb6dfac90168532de8470beec6ac5dd196dcc50e0e679940",
        7: "d1d499f9b6ebd9a41c1aa6c5ef6043af8d96bd8b673e808510dd99a372e63ace",
    }[revision], "framework changed")
    check(aggregate(patch, files(patch)) == "78717056fb3195790dd9fee90a624be7e09a9d3bcad4d5443b21986f77d2a059",
          "java.base patch changed")
    aidl = pinned(stock, "host/linux-x86/bin/aidl", "2f7c4260143406ab7feb9cf7e27fd6746f512b71250d30e76d271a9f0dcf6324")
    pre = pinned(stock, "soong/framework.aidl", "f23af11abf91115aaa4de52b43248989aab7e730af25337c1784edd53157c825")
    sdk = pinned(frozen, "prebuilts/sdk/36/public/android.jar",
                 "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86"
    java = pinned(jdk, "bin/java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    javac = pinned(jdk, "bin/javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    kotlin = frozen / "external/kotlinc"
    kotlinc = pinned(kotlin, "bin/kotlinc", "64d62a197fbec5f32f77c6724cce33ead4034b2ec3f873c056cde19fe00f324e")
    plugin = pinned(kotlin, "lib/kotlinx-serialization-compiler-plugin.jar",
                    "659dc601a79d64be368035a2936e12f327de49d0f16c42e52d2e1ec09dd27943")
    stdlib = pinned(kotlin, "lib/kotlin-stdlib.jar",
                    "65d12d85a3b865c160db9147851712a64b10dadd68b22eea22a95bf8a8670dca")
    base = stock / "soong/.intermediates"
    system = base / "libcore/core-all-system-modules/android_common/system"
    pinned(system, "lib/modules", "e887a8f9a749744c35d1db23b8f06f73071a40da4550a48e1c4af7894bbbd81b")
    jars = [pinned(base, n, pin) for n, pin in CP.items()]
    vm = ["-XX:ActiveProcessorCount=4", "-XX:-UsePerfData", "-Djava.io.tmpdir=" + str(work)]
    j = [java, "-Xmx512m", *vm]
    cc = [javac, "-J-Xmx768m", *["-J" + a for a in vm]]
    kc = [kotlinc, "-J-Xmx900m", *["-J" + a for a in vm], "-jvm-target", "17"]
    opts = dict(cwd=work, check=True, env={"JAVA_HOME": str(jdk), "TMPDIR": str(work), "PATH": "/usr/bin:/bin",
                                         "HOME": str(work), "LC_ALL": "C.UTF-8"})
    run([aidl, "--lang=java", "--min_sdk_version=36", "-I" + str(fw), "-I" + str(core),
         "-p" + str(pre), "-oipc", *sorted((fw / G).glob("*.aidl"))], **opts)
    ipc = work / "ipc"
    generated = files(ipc, "*.java")
    check(generated == [G + "/IEmulatedSettingObserver.java", G + "/IGms2Gca.java"], "unexpected IPC")
    run([*cc, "--release", "17", "-proc:none", "-cp", sdk, "-d", "public", ipc / generated[0]], **opts)
    platform = [*cc, "-source", "17", "-target", "17", "-XDstringConcat=inline", "--system", system,
                "--patch-module", "java.base=" + str(patch)]
    run([*platform, "-proc:none", "-cp", ":".join(map(str, [classes, *jars])), "-d", "bridge",
         *(ipc / n for n in generated), *(fw / n for n in files(fw, "*.java"))], **opts)
    print("SDK callback, framework caller, resolver, guarded trust lookup and AIDL compiled", flush=True)

    gen = work / "generated"
    original = companion / "gen"
    inputs = [n for n in files(original, "*.java") if Path(n).name != "R.java" or n == PACKAGE + "/R.java"]
    for n in inputs:
        lines = regular(original, n).read_bytes().splitlines(keepends=True)
        if len(lines) > 3 and lines[2].startswith(b" * Using: "):
            lines[2] = b" * Using: (host invocation)\n"
        (gen / n).parent.mkdir(parents=True, exist_ok=True)
        (gen / n).write_bytes(b"".join(lines))
    check(aggregate(gen, inputs) == "7171b549099d4059a27e8811aa9a9a1d546c0c8652671fcc8e03948c5b8b400e",
          "companion generated inputs changed")
    safe = frozen / "packages/modules/AppSearch/framework/java/android/app/appsearch/safeparcel"
    parcel = sorted(p.name for p in safe.glob("*.java"))
    check(aggregate(safe, parcel) == "6bd3514c042463e0e8731d76d4e6fde8c23848c126b8c4932bfddaf1ae169f09",
          "safeparcel changed")
    deps = [p for p in resolve(base) if p.suffix == ".jar"]
    check(aggregate(base, [str(p.relative_to(base)) for p in deps]) ==
          "f8528c2249b27fcb6144c704cc28e1cdaaa2b2fc90161e9c5c98751e731866ad", "dependency jars changed")
    annotation = pinned(frozen, "prebuilts/sdk/current/androidx/m2repository/androidx/annotation/"
                        "annotation-jvm/1.11.0-alpha01/annotation-jvm-1.11.0-alpha01.jar",
                        "0ede7cf06eb15210786f0dedd2a436906ec70f320749ccc12ffdbdfd342852b8")
    processor = pinned(base, "packages/modules/AppSearch/safeparcel-processor/safeparcel-annotation-processor/"
                       "linux_glibc_common/withres/safeparcel-annotation-processor.jar",
                       "5a412f72dd96a1fa83b94049791f812b270d88a8d8bca2e0b9546fd2a4c56028")
    tools = stock / "host/linux-x86/framework"
    jarjar = pinned(tools, "jarjar.jar", "e66d49ed38d39cb2f0ea74435b4d0250b79a807e68fb1d5960a37c5b3f1a6853")
    d8 = pinned(tools, "d8.jar", "a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc")
    cp = ":".join(map(str, ["bridge", classes, *jars, annotation, *deps]))
    src = app / "src"
    java_src = [*(src / n for n in files(src, "*.java")), *(gen / n for n in inputs), *(safe / n for n in parcel)]
    run([*kc, "-Xplugin=" + str(plugin), "-cp", cp, "-d", "kotlin-out",
         *(src / n for n in files(src, "*.kt")), *java_src], **opts)
    run([*platform, "-cp", f"kotlin-out:{stdlib}:{cp}", "-processorpath", processor,
         "-processor", "android.app.appsearch.safeparcel.SafeParcelProcessor", "-s", "creators",
         "-d", "classes", *java_src], **opts)
    jar(work / "app.jar", work / "classes", work / "kotlin-out")
    run([*j, "-jar", jarjar, "process", app / "jarjar-rules.txt", "app.jar", "relocated.jar"], **opts)
    run([*j, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
         "--output", "compat.zip", "relocated.jar"], **opts)
    with ZipFile(sdk) as z:
        missing = absent_types(work / "compat.zip", set(z.namelist()))
    check("Landroid/database/IContentObserver;" not in missing and
          "L" + G + "/IEmulatedSettingObserver;" in missing, "unexpected callback types")
    print("Companion DEX contains dedicated observer and no IContentObserver,", len(missing), "non-SDK types")
    boot, _ = baseline(stock, frozen)
    data = veridex(frozen, stock, boot, work / "compat.zip",
                   "5e7ae6873551aa90a1f5962dc673d7b5dd05446071fd4409a6dae5ffe03f4fad",
                   "06c09fd32b86236acbb4e71817332c82751cb8b69606f68596e2c90e0440b1ab")
    with regular(stock, FLAGS).open() as stream:
        public = {s.partition(",")[0] for s in stream if "public-api" in s.strip().split(",")[1:]}
    inspect(data, public)
    check(data.count(": Linking sdk,") == 493 and data.count(": Linking invalid ") == 229 and
          "IEmulatedSettingObserver;->changed(I)V" in data and
          "Landroid/os/IInterface;->asBinder()Landroid/os/IBinder;" in public,
          "observer link inventory changed")
    from exercise import exercise
    exercise(work, kc, cc, j, stdlib, opts, revision, preview / "tree")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "host", "companion"):
        parser.add_argument(name, type=Path)
    args = [p.resolve(strict=True) for p in vars(parser.parse_args()).values()]
    with TemporaryDirectory(prefix="observer-") as tmp:
        check(all(":" not in str(p) for p in [*args, tmp]), "classpath separator in path")
        build(*args, Path(tmp).resolve())
