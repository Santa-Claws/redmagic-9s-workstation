"""Generate an isolated public-API subset. Never change the preview."""
from argparse import ArgumentParser
from pathlib import Path
import re
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "hidden-check"))
from audit import aggregate, baseline, check, digest, FLAGS, regular
from probe import pinned
from companion import absent_types, inspect

PACKAGE = "app/grapheneos/gmscompat"
APP = "packages/apps/GmsCompat/src/" + PACKAGE
PINS = {
    "StorePrompt.kt": "c8afdd155197851cea95c92893cea73eef272205e48e39101f2179b3b097c869",
    "PersistentFgService.java": "d83a181a860aba4eb7a720fc59ff3253814ef925f7a3a6a539deaa787b939fef",
    "GmsCompatConfigParser.java": "cd7b24689f8c2c98d2cfed1dc161464556f6a7507e490db8c476d22e446c56a7",
    "NotableInterface.kt": "e3ff645566b162783585ef198eb8d61f7eabaab8a12b771375d52a21d754967a",
    "BinderDefs.kt": "2f5543262a7c9fa18260aeaa6057bdbbb4820794a2866ef5c5d9140b30ff58a7",
}


def generate(preview, dest, revision=6):
    pinned(preview, "inventory.json", {
        6: "c96f17f10dad0caf4024caabbcec5e2e086bb3d0007c7bb341ff5f5e9b7e1152",
        7: "26906adb529a232dc1e91e89740198513fe85c0bba50c041ce13d1bbf5c5f46e",
    }[revision])
    files = {key: pinned(preview / "tree" / APP, key, pin).read_text() for key, pin in PINS.items()}
    policy = files["StorePrompt.kt"].split("// BEGIN pure checks\n")[1].split("// END pure checks")[0]
    files["StorePrompt.kt"] = (HERE / "StorePrompt.kt.in").read_text().replace("@POLICY@", policy)
    files["PublicApis.java"] = (HERE / "PublicApis.java").read_text()

    def replace(name, old, new):
        check(files[name].count(old) == 1, "unexpected source " + name)
        files[name] = files[name].replace(old, new)

    replace("PersistentFgService.java", "ctx.getMainThreadHandler()", "PublicApis.mainHandler(ctx)")
    replace("GmsCompatConfigParser.java", "App.ctx().getApplicationInfo().longVersionCode",
            "PublicApis.selfVersion(App.ctx())")
    for name in ("NotableInterface.kt", "BinderDefs.kt"):
        replace(name, "ActivityManager.procStateToString(processState)", "processState")
    dest.mkdir(mode=0o700, exist_ok=False)
    for key, value in files.items():
        (dest / key).write_text(value)


def test(frozen, stock, preview, work):
    boot, _ = baseline(stock, frozen)
    src = work / "src"
    generate(preview, src)
    sdk = pinned(frozen, "prebuilts/sdk/36/public/android.jar",
                 "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86"
    java = pinned(jdk, "bin/java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    javac = pinned(jdk, "bin/javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    kotlin = frozen / "external/kotlinc"
    kotlinc = pinned(kotlin, "bin/kotlinc", "64d62a197fbec5f32f77c6724cce33ead4034b2ec3f873c056cde19fe00f324e")
    stdlib = pinned(kotlin, "lib/kotlin-stdlib.jar",
                    "65d12d85a3b865c160db9147851712a64b10dadd68b22eea22a95bf8a8670dca")
    d8 = pinned(stock, "host/linux-x86/framework/d8.jar",
                "a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc")
    env = {"PATH": "/usr/bin:/bin", "JAVA_HOME": str(jdk), "TMPDIR": str(work),
           "HOME": str(work), "LC_ALL": "C.UTF-8"}
    opts = dict(cwd=work, env=env, check=True)
    jvm = ["-Xmx512m", "-XX:ActiveProcessorCount=3", "-XX:-UsePerfData", "-Djava.io.tmpdir=" + str(work)]
    prompt = src / "StorePrompt.kt"
    tests = work / "Tests.kt"
    tests.write_text(prompt.read_text().split("internal class StorePrompt")[0] +
                     (HERE / "Tests.kt.in").read_text().split("\n", 1)[1])
    # Run the same private functions in a second package, never DEX the test runner.
    tests.write_text(tests.read_text().replace("package app.grapheneos.gmscompat", "package synthetic"))
    run([kotlinc, *["-J" + arg for arg in jvm], "-no-jdk", "-no-stdlib", "-no-reflect",
         "-jvm-target", "17", "-cp", f"{sdk}:{stdlib}", "-d", "classes", prompt, tests], **opts)
    run([java, *jvm, "-cp", "classes:" + str(stdlib), "synthetic.TestsKt"], **opts)
    run([javac, "-proc:none", "-source", "8", "-target", "8", "-bootclasspath", sdk,
         "-d", "classes", src / "PublicApis.java"], **opts)
    classes = work / "classes" / PACKAGE
    run([java, *jvm, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
         "--lib", sdk, "--classpath", stdlib, "--output", "subset.zip", *sorted(classes.glob("*.class"))], **opts)
    dex = work / "subset.zip"
    with ZipFile(sdk) as z:
        check(not absent_types(dex, set(z.namelist())), "platform type missing from public SDK")
    check(aggregate(stock, boot, "out/") == "f1a96ba710c6c7432d426f6dd43cbfa7d9a49a50e3a9e9db1c14f5f3ec0d7934",
          "boot inputs changed")
    veridex = pinned(frozen, "prebuilts/module_sdk/art/current/host-exports/x86_64/bin/veridex",
                     "889ab10f6037f965adaf40c22e8d2521af33da0c44e5c5815e788a7bdaf7bcac")
    stubs = ":".join(str(stock / name[4:]) for name in boot)
    data = run([veridex, "--target-sdk-version=36", "--dex-file=" + str(dex), "--core-stubs=" + stubs,
                "--api-flags=" + str(stock / FLAGS)], capture_output=True, **opts).stdout.decode()
    with regular(stock, FLAGS).open() as stream:
        public = {s.partition(",")[0] for s in stream if "public-api" in s.strip().split(",")[1:]}
    inspect(data, public)
    refs = re.findall(r"^#\d+: Linking (\S+) (\S+) use", data, re.M)
    check(len(refs) == 65 and digest(dex) == "fd522943e60f4b7e7b339292473b5ef7948da6e5d5229cd35eeed37819e6923b",
          "unexpected public subset")
    direct = {name for label, name in refs if label.startswith("sdk,")}
    check(len(direct) == 49 and direct <= public, "non-public SDK reference")
    session = "Landroid/content/pm/PackageInstaller$SessionInfo;->"
    check({session + n for n in (
        "getSessionId()I", "getInstallerUid()I", "getInstallerPackageName()Ljava/lang/String;",
        "getUser()Landroid/os/UserHandle;", "isPreApprovalRequested()Z", "isSealed()Z",
        "isCommitted()Z", "getAppPackageName()Ljava/lang/String;")} <= direct, "missing getter")
    # Veridex has only boot stubs. Classify this exact sample's misses individually.
    inherited = kotlin_count = 0
    for flag, member in refs:
        if member in direct:
            continue
        check(flag == "invalid", "restricted member")
        if member.startswith("Lkotlin/"):
            kotlin_count += 1
            continue
        owner, desc = member.split(";->")
        if owner == "Landroid/os/Bundle":
            base = "Landroid/os/BaseBundle"
        elif owner in ("Landroid/content/pm/ActivityInfo", "Landroid/content/pm/ApplicationInfo"):
            base = "Landroid/content/pm/" + ("PackageItemInfo" if desc.startswith(("packageName:", "name:"))
                                             else "ComponentInfo")
        else:
            raise ValueError("unexpected unresolved owner")
        check(base + ";->" + desc in public, "unverified inherited member")
        inherited += 1
    check((inherited, kotlin_count) == (8, 8), "unexpected reference counts")
    print("Verified all eight session getters, eight inherited public matches and eight Kotlin references")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "preview"):
        parser.add_argument(name, type=Path)
    opts = parser.parse_args()
    with TemporaryDirectory(prefix="public-companion-") as tmp:
        test(opts.frozen.resolve(), opts.stock.resolve(), opts.preview.resolve(), Path(tmp).resolve())
