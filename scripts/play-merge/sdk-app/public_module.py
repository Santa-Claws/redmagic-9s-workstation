"""Build a disposable java.base from the public Android SDK for Java 17 sources."""
from pathlib import Path
from shutil import copyfile
from subprocess import run
from zipfile import ZipFile
import re

from full import pinned, check


def java_base(work, sdk, cc, options):
    jdk = Path(options["env"]["JAVA_HOME"])
    jmod = pinned(jdk, "bin/jmod", "46d1963813dfd5141c44d89a25382861f105dfabb0448a41db188444536428bc")
    jlink = pinned(jdk, "bin/jlink", "cf5cfcaf7762d1ea0bced4cf1505ccc9f8ebade87d4dfd3f7870b2b86e96b5d1")
    jrt = pinned(jdk, "lib/jrt-fs.jar", "a4be90296718af401080e1a2d83d786b144e170d8d8428be70d3ebf0bbe3c7e3")
    core = pinned(sdk.parent, "core-for-system-modules.jar",
                  "4afd3df39082ca1ca32a1effeaff7971d878e75bd01a68a4205c105deec4c559")
    with ZipFile(core) as z, ZipFile(sdk) as public:
        classes = {n for n in z.namelist() if n.endswith(".class")}
        check(len(classes) == 1725 and classes - set(public.namelist()) == {
            "java/lang/invoke/" + name + ".class"
            for name in ("LambdaMetafactory", "SerializedLambda", "StringConcatFactory")
        }, "unexpected SDK core classes")

    # Follow build/soong/java/system_modules.go, using only API 36 public stubs.
    packages = sorted({n.rsplit("/", 1)[0].replace("/", ".") for n in classes})
    check(all(re.fullmatch(r"[a-zA-Z0-9_.]+", name) for name in packages), "bad package")
    out = work / "sdk-java-base"
    out.mkdir()
    source = out / "module-info.java"
    source.write_text("module java.base {\n" + "".join("    exports " + name + ";\n"
                                                        for name in packages) + "}\n")
    run([*cc, "--system=none", "--patch-module=java.base=" + str(core), "-proc:none", source],
        timeout=40, **options)
    archive = out / "module.jar"
    with ZipFile(archive, "x") as dest, ZipFile(core) as src:
        dest.write(out / "module-info.class", "module-info.class")
        for name in sorted(classes):
            dest.writestr(name, src.read(name))
    mods = out / "jmod"
    mods.mkdir()
    image = out / "system"
    vm = ["-J-Xmx512m", "-J-XX:ActiveProcessorCount=4", "-J-XX:-UsePerfData", "-J-Djava.io.tmpdir=" + str(work)]
    run([jmod, *vm, "create", "--module-version", "21.0.4", "--target-platform", "LINUX-OTHER",
         "--class-path", archive, mods / "java.base.jmod"], timeout=45, **options)
    run([jlink, *vm, "--module-path", mods, "--add-modules", "java.base", "--output", image,
         "--disable-plugin", "system-modules"], timeout=45, **options)
    copyfile(jrt, image / "lib/jrt-fs.jar")
    return image
