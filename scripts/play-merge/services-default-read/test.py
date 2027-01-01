# SPDX-License-Identifier: Apache-2.0
"""Offline Android 16 routing and empty preference controls. No endpoint."""
from hashlib import file_digest
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "android-lab"))
import host

PKG = Path("com/android/internal/gmscompat")


def pin(path, digest):
    with path.open("rb") as stream:
        host.require(file_digest(stream, "sha256").hexdigest() == digest, f"drift in {path.name}")
    return path


def lines(path, first, last):
    return "\n".join(path.read_text().splitlines()[first-1:last])


def compile_reads(frozen, work, root):
    storage = pin(work / "services-compile/cache/PrivSettings.kt",
                  "05140575529a5d5e85636680c994a3cc25be9f8af26d6ecf806f73360f0160c3")
    binder = pin(work / "services-input/1011/src/app/grapheneos/gmscompat/BinderGms2Gca.kt",
                 "e4266a9a07274a322e71d7335081f9678c49cce78eadab2bbc34f27f6d835e23")
    src = root / "Reads.kt"
    src.write_text(lines(storage, 1, 5) + "\n" + lines(storage, 11, 32) + """
}
private fun logd(block: () -> String): Nothing = error("unexpected logging")
object App {
    @JvmField var ctx: Context? = null
    fun deviceProtectedStorageContext(): Context = checkNotNull(ctx)
}
class PrivateGetter(private val privSettings: PrivSettings) {
""" + lines(binder, 416, 418).replace("override ", "") + "\n}\n")
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86"
    compiler = frozen / "external/kotlinc/lib"
    pin(compiler / "kotlin-compiler.jar",
        "cb2b7b0b82ad5b6ddc2e8c6c41c73e837a2b42e2abf64af64dda1b6173609790")
    stdlib = pin(compiler / "kotlin-stdlib.jar",
                 "65d12d85a3b865c160db9147851712a64b10dadd68b22eea22a95bf8a8670dca")
    sdk = pin(frozen / "prebuilts/sdk/36/public/android.jar",
              "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    subprocess.run([jdk / "bin/java", "-Xmx500m", "-XX:ActiveProcessorCount=2", "-XX:-UsePerfData",
                    f"-Djava.io.tmpdir={root}", "-cp", compiler / "*",
                    "org.jetbrains.kotlin.cli.jvm.K2JVMCompiler", "-no-stdlib", "-no-reflect",
                    "-jvm-target", "17", "-jdk-home", jdk, "-classpath", f"{sdk}:{stdlib}",
                    "-d", root / "classes", src], cwd=root, check=True, timeout=90,
                   env={"HOME": str(root), "TMPDIR": str(root), "PATH": "/usr/bin:/bin",
                        "LANG": "C.UTF-8"}, stdin=subprocess.DEVNULL)
    return stdlib


def stage(out, tree, build, root, stdlib):
    core = tree / "frameworks/base/core/java"
    settings = pin(core / "android/provider/Settings.java",
                   "3bee586bafca58b9af54f039e200b1ec781caa78943d2d06b0219415662447af")
    hooks = pin(core / PKG / "GmcPrivSettingsHooks.java",
                "5eb5d3bbe88b98135c3a5905a1d7aad69b0e21312e47c37e2c6171bffc90adc8")
    module = pin(core / "android/app/compat/gms/GmsModuleHooks.java",
                 "7dcdabb3eb0a4116965a22f4df2fb79ef5a33c7f826d8adc76b62ba92d8e2548")
    pin(core / PKG / "GmsHooks.java",
        "d0a818dae34d9a52514e766e874818f93d20e2b54619901fde3287a3a3e40d77")
    pin(core / PKG / "PlayStoreHooks.java",
        "1485071f0ddb62f75ff2a7da7560da3c08d54a5c90f00266efb6d6983f73876f")
    pin(core / PKG / "GmsCompatApp.java",
        "9727317d002ed729e8aea6c71b410f2c0e790ec2a4f0b2899dc6ccda2d97ef3c")
    wire = pin(build / "gen" / PKG / "IGms2Gca.java",
               "2e8d8dd24a49e65d5ecfbf80920841391d4b23eca092fc6a415a4d5483ac6f24").read_text()
    for code, method in enumerate(("getConfig", "privSettingsGetString", "privSettingsPutString",
                                  "privSettingsPutStrings"), 13):
        host.require(f"TRANSACTION_{method} = (android.os.IBinder.FIRST_CALL_TRANSACTION + {code});"
                     in wire, "transaction mismatch")
    trial = (HERE / "ReadTrial.java.in").read_text()
    for token, method in {
        "NAMESPACE": lines(settings, 3643, 3653),
        "ROUTE": lines(settings, 3739, 3746).replace("GmsCompat.isEnabled()", "selected"),
        "CONSTANT": lines(hooks, 25, 25), "CONFIG": lines(hooks, 81, 84),
        "GETTER": lines(hooks, 86, 88), "DEVICE": lines(module, 103, 105),
    }.items():
        host.require(trial.count(f"@{token}@") == 1, "template drift")
        trial = trial.replace(f"@{token}@", method)
    (out / "ReadTrial.java").write_text(trial)
    shutil.copyfile(pin(HERE.parent / "services-sdk/Request.java",
                        "fb46e8070cf4ef864ae81506f8ce1c7ae8df3481eb6522264ed66f94db29e122"),
                    out / "Request.java")
    shutil.copytree(root / "classes/app", out / "deps/app")
    with ZipFile(stdlib) as lib:
        for name in lib.namelist():
            if name.startswith("kotlin/") and name.endswith(".class") and ".." not in Path(name).parts:
                lib.extract(name, out / "deps")


def main(lab, tree, build, scratch):
    frozen, work = lab / "frozen", lab / "companion-lab"
    config = pin(work / "new-config/gmscompat_config",
                 "696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd")
    host.require([line for line in config.read_text().splitlines() if line.startswith("[[")] == [
        "[[flags]]", "[[stubs]]", "[[versionMap]]", "[[stubs_12.1]]",
        "[[GmsServiceBroker_self_permission_bypass]]", "[[force_default_flags]]",
        "[[force_ComponentEnabledSettings]]", "[[spoof_self_permission_checks_v2]]"
    ], "review v179 sections")
    with TemporaryDirectory(dir=host.private(scratch)) as tmp:
        root = Path(tmp)
        stdlib = compile_reads(frozen, work, root)
        host.RUN = host.RUN.replace("-Xmx1650m", "-Xmx850m")
        host.run(frozen, work / "android16-host/input", root,
                 lambda out: stage(out, tree, build, root, stdlib), "app.grapheneos.gmscompat.ReadTrial")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit("test.py OWNER_LAB SERVICES_SOURCE_TREE NO_LOCATION_BUILD PRIVATE_SCRATCH")
    main(*(Path(p).resolve() for p in sys.argv[1:]))
