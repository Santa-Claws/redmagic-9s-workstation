"""Build a permission-free, unsigned two-UID replay of the SDK core client transaction."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import runpy
import shutil
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
PROVIDER = HERE.parent / "sdk-provider"
sys.path[:0] = [str(HERE.parent / n) for n in ("sdk-core", "sdk-app")]
from run_sdk import policy_runner as runner
import protocol
from generate import check, replace, PACKAGE
from runtime import toolchain, pinned

PAIR = "org.redmagicworkstation.protocoltrial"
factory = runpy.run_path(str(pinned(PROVIDER, "build.py",
    "e65bdd8e367c252abb0bf5d65a3f75f7267019cf7b1309f8706887e0013985d8")))
PINS = {
    "receiver": "6c7ac5f5d8fbd7256dfd24a2f0f45161aa3503495cc53e69c7bbd22f29c95b30",
    "client": "085ec298c2e96d7e9d958838a0f87fa2cecbf1eb88a522c30221e4c29e9460c1",
}


def template(file, digest):
    return pinned(PROVIDER, file, digest).read_text().replace(factory["BASE"], PAIR)


def receiver(src, stage):
    def read(name, digest):
        return pinned(src, name, digest).read_text()

    # Initialize device-protected preferences on the provider's main thread, without channels.
    app = read("App.java", "d07935bedb28205e83749e142597ace77a628a2a616ddd8136924bc697857327")
    app = replace(app, "import app.grapheneos.gmscompat.DisabledContract.GmsCompatApp;", "")
    app = replace(app, "GmsCompatApp.PKG_NAME", '"' + PAIR + '.receiver"')
    app = app[:app.index("            notificationManager =")] + app[app.index("        }\n    }\n\n    public static Context ctx()"):]
    (stage / "App.java").write_text(app)
    provider = template("RpcProvider.java", "0b0cfe4d4e3f19c156a156c30deb716b40334cde097ba299e447e577a1496535")
    provider = replace(provider, "No App initialization, storage, notification or service.",
                       "Initialize private preference reads without notification or service startup.")
    (stage / "RpcProvider.java").write_text(replace(provider, "return true;",
        "App.maybeInit(getContext());\n        return App.preferences() != null;"))
    receipt = template("trial/Receipt.java", "64bcfe26fbe2f5761a0df703576479cbf284686382146b051dfffb34772f3a95")
    receipt = replace(receipt, "Returns a plain, empty Binder without an interface or methods.",
                      "Returns the restricted SDK core client Binder.")
    receipt = replace(receipt, "static Bundle forClient(Context ctx, String name) {",
                      "static void checkPair(Context ctx, String name) {")
    receipt = replace(receipt, "        Bundle result =", """    }

    static Bundle forClient(Context ctx, String name) {
        checkPair(ctx, name);
        Bundle result =""")
    (stage / "Receipt.java").write_text(replace(receipt, "new Binder()", "BinderClientOfGmsCore2Gca.INSTANCE"))

    # A handle can be forwarded. Preserve SdkIdentity and check the pair on every call.
    role = read("Role.kt", "b7fbdbe9bc805f1770ecfa25842fc3f8bd1f4b08289fbe8050b0efdd5faa1d50")
    role = role[:role.index("internal fun checkProcessRole")].rstrip() + ".also { Receipt.checkPair(ctx, it) }\n"
    utils = read("Utils.kt", "ec85c5e990113a9893275b020c13fd08c2f2ed47c6eb5c227a106a91e0d3560c")
    (stage / "Role.kt").write_text(role + utils[utils.index("fun verifyCallerPkg("):utils.index("const val APP_INFO_ITEM_PERMISSIONS")])
    for name, digest in (("SdkIdentity.java", "e1ba412affe1c32073049b0a04338a0e3598951394952506b835d38a0e26cb98"),
                         ("BinderUse.kt", "13299dcea173f83b744c903afab6da8733ce54ca7e32174b2a9f4da8ba95cd66")):
        (stage / name).write_text(read(name, digest))
    name = "BinderClientOfGmsCore2Gca.kt"
    obj = read(name, "2f5ef1012143c4037576330390189978eff02e38a8a181983523a06113ba9243")
    # Keep the two synchronous implementations verbatim. No notification dispatch.
    (stage / name).write_text(obj[:obj.index("    override fun showMissing")] + """
    override fun showMissingAppNotification(pkgName: String) { requireClient(App.ctx(), null) }
    override fun showPlayIntegrityNotification(pkgName: String, isBlocked: Boolean) { requireClient(App.ctx(), pkgName) }
    override fun onGoogleIdCredentialOptionInit() { requireClient(App.ctx(), null) }
}
""")


def client(stage):
    code = template("trial/Run.java", "1f151e6a5678e1161554039e15fe3ae1bb81b8b073349089279ee41604c6daa7")
    code = replace(code, "import android.app.Activity;",
                   "import android.app.Activity;\nimport app.grapheneos.gmscompat.wire.IClientOfGmsCore2Gca;")
    code = replace(code, "return descriptor == null || descriptor.isEmpty() ? token : null;", """
        if (!"com.android.internal.gmscompat.IClientOfGmsCore2Gca".equals(descriptor)) return null;
        IClientOfGmsCore2Gca api = IClientOfGmsCore2Gca.Stub.asInterface(token);
        String caller = BASE + ".client";
        if (api.noteBinderUse(caller, 17, "trial.unknown") != 0) return null;
        try {
            api.noteBinderUse(PEER, 17, "trial.unknown");
            return null;
        } catch (SecurityException expected) {}
        try {
            api.noteBinderUse(caller, 17, "com.google.android.gms.location.internal.IGoogleLocationManagerService");
            return null;
        } catch (SecurityException expected) {
            if (!"Unsupported location redirection".equals(expected.getMessage())) return null;
        }
        try {
            api.getGmsCoreFileProxyService();
            return null;
        } catch (SecurityException expected) {}
        return api.noteBinderUse(caller, 17, "trial.after") == 0 ? token : null;""")
    code = replace(code, "second == null || first == second", "second == null")
    (stage / "Run.java").write_text(code.replace("PROVIDER_TRIAL", "PROTOCOL_TRIAL"))


def pair(frozen, stock, core, dest):
    sdk, _, java, javac, r8, d8 = toolchain(frozen, stock)
    tools = frozen / "prebuilts/sdk"
    aapt, align = [pinned(tools, n, h) for n, h in factory["PINS"].items() if n.endswith(("aapt2", "zipalign"))]
    kotlin = frozen / "external/kotlinc"
    vm = ["-Xmx640m", "-XX:ActiveProcessorCount=3", "-XX:-UsePerfData"]
    flags = ["-J" + i for i in vm]
    wire = core / "startup-app" / PACKAGE / "wire"
    ipc = [wire / "IClientOfGmsCore2Gca.java", wire / "fileservice/IFileProxyService.java"]
    for kind in ("receiver", "client"):
        stage = core / kind
        stage.mkdir()
        opts = dict(cwd=stage, check=True, timeout=90, env=dict(PATH="/usr/bin:/bin", LC_ALL="C.UTF-8",
                    HOME=str(stage), TMPDIR=str(stage), JAVA_HOME=str(java.parent.parent)))
        libs = []
        classes = stage / "classes"
        classes.mkdir()
        if kind == "receiver":
            receiver(core / "module/src" / PACKAGE, stage)
            run([kotlin / "bin/kotlinc", *flags, "-jvm-target", "17", "-no-jdk", "-no-reflect", "-no-stdlib",
                 "-cp", f"{sdk}:{kotlin}/lib/kotlin-stdlib.jar", "-d", classes, *sorted(stage.glob("*.kt")),
                 *sorted(stage.glob("*.java")), *ipc], **opts)
            libs.append(pinned(core, "closure/deps.zip",
                               "872faf8da7cc0fb78c58798a28f9fb2f70b2ad489d402a959a837ffeea87024b"))
        else:
            client(stage)
        run([javac, *flags, "--release", "17", "-proc:none", "-sourcepath", "", "-cp", f"{sdk}:{classes}",
             "-d", classes, *sorted(stage.glob("*.java")), *ipc], **opts)
        run([java, *vm, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
             "--output", "trial.zip", *sorted(classes.rglob("*.class")), *libs], **opts)
        run([java, *vm, "-cp", r8, "com.android.tools.r8.tracereferences.TraceReferences",
             "--check", "--lib", sdk, "--source", "trial.zip"], **opts)
        with ZipFile(stage / "trial.zip") as z:
            check(z.namelist() == ["classes.dex"], "unexpected dex payload")
            dex = z.read("classes.dex")
        check(all(x in dex for x in (b"noteBinderUse", b"IClientOfGmsCore2Gca", b"getGmsCoreFileProxyService"))
              and not any(x in dex for x in (b"IGms2Gca", b"Notifications;", b"PersistentFgService", b"startService",
                                             b"loadLibrary", b"AssetCaps;", b"PrivSettings;")), "protocol scope")
        xml = stage / "AndroidManifest.xml"
        xml.write_text(factory["manifest"](kind).replace(factory["BASE"], PAIR))
        run([aapt, "link", "-I", sdk, "--manifest", xml, "-o", "raw.apk"], **opts)
        info = run([aapt, "dump", "xmltree", "raw.apk", "--file", "AndroidManifest.xml"],
                   capture_output=True, text=True, **opts).stdout
        check("permission" not in info and PAIR + "." + kind in info, "unexpected manifest")
        with ZipFile(stage / "raw.apk", "a") as z:
            z.writestr(ZipInfo("classes.dex"), dex)
        apk = core / (kind + "-unsigned.apk")
        run([align, "4", "raw.apk", apk], **opts)
        run([align, "-c", "4", apk], **opts)
        with ZipFile(apk) as z:
            check(sorted(z.namelist()) == ["AndroidManifest.xml", "classes.dex", "resources.arsc"]
                  and z.read("classes.dex") == dex, "unexpected APK contents")
        digest = sha256(apk.read_bytes()).hexdigest()
        print(kind, digest, flush=True)
        check(digest == PINS[kind], "unexpected unsigned APK")
    dest.mkdir(mode=0o700)
    for kind in ("receiver", "client"):
        apk = core / (kind + "-unsigned.apk")
        shutil.copyfile(apk, dest / apk.name)


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "host", "companion", "out"):
        cli.add_argument(name, type=Path)
    f, s, h, c, out = [p.resolve() for p in vars(cli.parse_args()).values()]
    check(not out.exists() and not out.is_relative_to(HERE.parents[2]), "choose fresh private output")
    factory["framework"](h / "overlay/tree")
    with TemporaryDirectory() as tmp:
        ref, work = Path(tmp) / "ref", Path(tmp) / "work"
        check(all(":" not in str(p) for p in (f, s, h, c, work)), "classpath separator")
        ref.mkdir()
        work.mkdir()
        runner.observer(f, s, h, c, ref, 7)
        runner.build(f, s, h, ref, work, protocol, 7)
        protocol.validate(f, s, c, work)
        pair(f, s, work, out)
