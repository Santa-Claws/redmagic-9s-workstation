"""Link only the Kotlin code used by the disabled protocol test. No APK signing or install."""
from pathlib import Path
import re
from subprocess import run
from zipfile import ZipFile, ZipInfo

from runtime import toolchain, checked_inputs, classes, check, pinned, inventory, baseline, veridex
from audit import FLAGS

HERE = Path(__file__).resolve().parent
JARS = {
    "app.jar": "6a7e94cd6efc0ace944200934d1d7019fdc3b04710b0ac7743b4b36db1923705",
    "relocated.jar": "e942c361044252919c6baa7c8715054aabd76913041db7003978886d8c91f12d",
}
MERGED = "0f4f5b467bb6e895004ef8e59022139acf426bd293efcb245e9cd01fad24dee1"
REPORT = "49d52ed3409c2af5a3e8e0df6c8d340a199e9fb9a0e9e5eeae5f5f0aadbf0d9e"
META = {"dalvik/annotation/" + n for n in
        "AnnotationDefault EnclosingClass InnerClass MemberClasses MethodParameters Signature SourceDebugExtension Throws".split()}
PM = "android/content/pm/"
PARENTS = {
    "android/os/Bundle": "android/os/BaseBundle",
    "android/os/RemoteException": "android/util/AndroidException",
    "android/util/AndroidException": "java/lang/Exception",
    "java/lang/Exception": "java/lang/Throwable",
    PM + "ActivityInfo": PM + "ComponentInfo",
    PM + "ComponentInfo": PM + "PackageItemInfo",
    PM + "ApplicationInfo": PM + "PackageItemInfo",
}


def hierarchy(java, sdk, opts):
    javap = pinned(java.parent, "javap", "1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf")
    paths = []
    with ZipFile(sdk) as z:
        for name in PARENTS:
            path = opts["cwd"] / (name.split("/")[-1] + ".class")
            path.write_bytes(z.read(name + ".class"))
            paths.append(path)
    out = run([javap, "-public", *paths], **opts, stdout=-1, text=True).stdout
    parents = {a.replace(".", "/"): b.replace(".", "/") for a, b in
               re.findall(r"^public (?:final )?class (\S+) extends (\S+)", out, re.M)}
    check(parents == PARENTS, "changed public SDK inheritance")
    return parents


def verify_flags(report, public, parents):
    links = re.findall(r"^#\d+: Linking (\S+) (\S+) use\(s\):", report, re.M)
    check(len(links) == 419 and len({member for _, member in links}) == 419
          and re.findall(r"^#(\d+):", report, re.M) == [str(i) for i in range(1, 421)], "changed link count")
    inherited = 0
    for flags, member in links:
        if flags == "invalid":
            inherited += 1
            # TraceReferences already checked the exact member against android.jar.
            # Resolve only these known class chains in the independently built flags.
            owner, tail = member[1:].split(";->")
            check(member.startswith("L") and member not in public, "unexpected member owner")
            while owner in parents:
                owner = parents[owner]
                if "L" + owner + ";->" + tail in public:
                    break
            else:
                raise ValueError("unresolved inherited member")
        else:
            check(flags in {"sdk,test-api", "sdk,core-platform-api,test-api"} and member in public,
                  "non-public direct link")
    check(inherited == 13, "changed inheritance count")
    refs = re.findall(r"^#\d+: Reflection (\S+) (\S+) use\(s\):", report, re.M)
    check(refs == [("sdk,test-api", "Landroid/os/Build$VERSION;->SDK_INT")]
          and refs[0][1] + ":I" in public, "unexpected reflection")


def verify(frozen, stock, work, dex):
    app = checked_inputs(work, JARS, dex)
    sdk, core, java, _, r8, d8 = toolchain(frozen, stock)
    lib = frozen / "external/kotlinc/lib"
    std = pinned(lib, "kotlin-stdlib.jar", "65d12d85a3b865c160db9147851712a64b10dadd68b22eea22a95bf8a8670dca")
    jet = pinned(lib, "annotations-13.0.jar", "ace2a10dc8e2d5fd34925ecac03e4988b2c0f851650c94b8cef49ba1bd111478")
    anno = pinned(frozen, "prebuilts/sdk/current/androidx/m2repository/androidx/annotation/annotation-jvm/"
                  "1.11.0-alpha01/annotation-jvm-1.11.0-alpha01.jar",
                  "0ede7cf06eb15210786f0dedd2a436906ec70f320749ccc12ffdbdfd342852b8")
    out = work / "closure"
    out.mkdir(mode=0o700)
    opts = dict(cwd=out, check=True, timeout=120, env=dict(PATH="/usr/bin:/bin", LC_ALL="C.UTF-8",
                                                           HOME=str(out), TMPDIR=str(out)))

    def tool(lib, name, *args):
        run([java, "-Xmx1100m", "-XX:ActiveProcessorCount=4", "-XX:-UsePerfData", "-Djava.io.tmpdir=" + str(out),
             "-cp", lib, "com.android.tools.r8." + name, *args], **opts)

    relocated = work / "relocated.jar"
    trace = "tracereferences.TraceReferences"
    tool(r8, trace, "--keep-rules", "--lib", sdk, "--source", app, "--target", std, "--output", "direct.pro")
    rules = pinned(HERE, "keep.pro", "6f2b4044038aaf6cc002ee9e6edb9376b15adda774dc2cc2e7647f6f0ab7edc4")
    pinned(out, "direct.pro", "269acdc8b12bdf9584f13952fcef3da3dd79a8e40591388c7b529b4f9f6f7a7a")
    tool(r8, "R8", "--release", "--classfile", "--lib", sdk, "--lib", core, "--lib", anno, "--lib", jet,
         "--pg-conf", rules, "--pg-conf", "direct.pro", "--output", "subset.jar", relocated, std)
    own = classes(relocated)
    subset = classes(out / "subset.jar")
    module = "META-INF/versions/9/module-info"
    deps = subset - own - {module}
    check((len(own), len(subset), len(deps)) == (152, 232, 79) and own | {module} <= subset
          and all(n.startswith("kotlin/") for n in deps), "unexpected Kotlin closure")
    with ZipFile(out / "subset.jar") as z, ZipFile(out / "libs.jar", "x") as libs:
        for name in sorted(deps):
            n = name + ".class"
            libs.writestr(ZipInfo(n), z.read(n))
    release = ("--release", "--min-api", "36", "--lib", sdk)
    tool(d8, "D8", *release, "--classpath", relocated, "--output", "deps.zip", "libs.jar")
    dep = pinned(out, "deps.zip", "872faf8da7cc0fb78c58798a28f9fb2f70b2ad489d402a959a837ffeea87024b")
    tool(r8, trace, "--check", "--lib", sdk, "--source", app, "--source", dep)
    tool(d8, "D8", *release, "--output", "merged.zip", app, dep)
    merged = pinned(out, "merged.zip", MERGED)
    tool(r8, trace, "--check", "--lib", sdk, "--source", merged)
    definitions, refs = inventory(merged)
    base, _ = inventory(app)
    runtime, _ = inventory(dep)
    api = classes(sdk)
    check(len(base) == 155 and runtime == deps and len(definitions) == 234 and definitions == base | runtime
          and not definitions & api and len(refs) == 383 and refs - definitions - api == META,
          "unexpected merged DEX inventory")
    boot, _ = baseline(stock, frozen)
    data = veridex(frozen, stock, boot, merged, MERGED, REPORT)
    with (stock / FLAGS).open() as f:
        public = {line.partition(",")[0] for line in f if "public-api" in line.strip().split(",")[1:]}
    verify_flags(data, public, hierarchy(java, sdk, opts))
    print("Disabled core linked 155 app and 79 Kotlin definitions, 419 public links and SDK_INT reflection")
