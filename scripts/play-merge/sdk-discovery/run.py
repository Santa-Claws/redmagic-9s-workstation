"""Compile the ordinary discovery adapter with the v179 SDK contracts. No APK or keys."""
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
from dictionary import check, require


def sources(frozen, host, root):
    tree = host / "overlay/tree"
    app = tree / "packages/apps/GmsCompat"
    manifest = require(app / "AndroidManifest.xml",
                       "87173da2349e7eab5c2315d92538e8d9cdbb405b9738c4d9f5099d802028dfdd")
    provider = require(app / "src/app/grapheneos/gmscompat/RpcProvider.kt",
                       "fc8e65e982a3b7a02898f7cea0e5a2cbe4def26389c247ffa921565419194813")
    require(provider.with_name("Role.kt"),
            "aad2d439365fa1aba774c01caf6b5377bf434a79a585bf86f28d134ff1b6854a")
    gca = tree / "frameworks/base/core/java/com/android/internal/gmscompat"
    donor = require(gca / "IClientOfGmsCore2Gca.aidl",
                    "040946dc88bdd951a35d7735e67da753497ffac435e35b3cf9cbfab55de51fae")
    check("BinderDef maybeGetBinderDef(" in donor.read_text(), "donor signature changed")
    client = require(gca / "GmsCompatApp.java",
                     "8137d934db0d18d558b9f2f7959cdff3752b6ac1169bd241da168cdfcdfa54fa")
    check('android:authorities="app.grapheneos.gmscompat.RpcProvider"' in manifest.read_text()
          and 'RPC_GET_BINDER_IClientOfGmsCore2Gca = 1;' in client.read_text()
          and 'KEY_BINDER = "binder";' in client.read_text()
          and 'requireClient(ctx, callingPackage ?: throw SecurityException())' in provider.read_text(),
          "provider contract")
    pm = frozen / "frameworks/base/services/core/java/com/android/server/pm"
    utils = require(pm / "AppsFilterUtils.java",
                    "10d1112948a187865ca7b740aead39dc266d52bf70cb64789257d9b3ecf737e1").read_text()
    impl = require(pm / "AppsFilterImpl.java",
                   "64dcde3911fbde75f144b3dda650e59f0279c2fc0ca7acac268879107a2e9af8").read_text()
    methods = "".join(utils[utils.index(start):utils.index(end)] for start, end in [
        ("public static boolean canQueryViaPackage", "public static boolean canQueryAsInstaller"),
        ("private static boolean matchesProviders", "private static boolean matchesPackage")])
    expr = impl.split("newIsForceQueryable = mForceQueryable.contains(")[1].split(";")[0]
    template = (HERE / "Visibility.java.in").read_text()
    startup.write(root / "Visibility.java", template.replace("@METHODS@", methods).replace(
        "@EXPRESSION@", "mForceQueryable.contains(" + expr))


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
    path = "client/org/redmagicworkstation/discovery/OrdinaryDiscovery"
    base = root / "caller" / startup.G
    check("int noteBinderUse(" in (base / "IClientOfGmsCore2Gca.java").read_text(),
          "reduced client signature changed")
    invoke(*cc, "-cp", sdk, "-d", "client", HERE / "OrdinaryDiscovery.java",
           base / "IClientOfGmsCore2Gca.java", base / "fileservice/IFileProxyService.java")
    code = invoke(jdk / "javap", "-p", "-c", path + ".class")
    entry = code.split(" boolean ready(android.content.Context);")[1].split("private static int lookup")[0]
    check(entry.split() == ["Code:", "0:", "iconst_0", "1:", "ireturn"] and
          "acquireUnstableContentProviderClient" not in code, "active default")
    check("InterfaceMethod com/android/internal/gmscompat/IClientOfGmsCore2Gca.asBinder:" in code
          and code.count("InterfaceMethod com/android/internal/gmscompat/IClientOfGmsCore2Gca.") == 1
          and "IBinder.transact:" not in code, "unexpected interface use")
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
    invoke(*cc, "-cp", cp, "-d", "tests", HERE / "Checks.java", root / "Visibility.java", clock)
    print(invoke(jdk / "java", "-cp", "tests" + os.pathsep + cp, "org.redmagicworkstation.discovery.Checks"), end="")


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "joint", "host", "scratch"):
        cli.add_argument(name, type=Path)
    *inputs, scratch = [p.resolve(strict=True) for p in vars(cli.parse_args()).values()]
    if (scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077
            or any(scratch.is_relative_to(p) for p in [*inputs, HERE.parents[2]])
            or any(os.pathsep in str(p) for p in [*inputs, scratch])):
        cli.error("use private external scratch and paths without classpath separators")
    with TemporaryDirectory(dir=scratch) as tmp:
        sources(inputs[0], inputs[3], Path(tmp))
        startup.prepare(*inputs[:3], Path(tmp))
        test(*inputs[:2], Path(tmp))


if __name__ == "__main__":
    main()
