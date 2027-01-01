"""Static dependency closure for the exact disabled SDK companion, with a separate DEX."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
import re
from subprocess import run
import sys
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sdk-package"))
from gate import aggregate, check, classes, digest, pinned, regular, resolve
from audit import baseline, veridex

APP = "9e0666bf1af4d50e78054f2b77938a92b03fc35f68dcd06092efa7bd40025bd0"
JARS = {"app.jar": "a93b02fdf8b3acc022b17a98de571a7a1fbe5e32eec0254f841a3aad703585b8",
        "relocated.jar": "d0e12ace1cfc001b03ec1a063fea977d520036af70ff3f50f1fdc03cddbcb6ad"}
SPI = "external/kotlinx.coroutines/ui/kotlinx-coroutines-android/resources/"
PROVIDERS = {
    "kotlinx.coroutines.CoroutineExceptionHandler":
    "3129b8edf6db07de6f8ff47695e2177c8bba4eed2962d3085c719e5acbb58a33",
    "kotlinx.coroutines.internal.MainDispatcherFactory":
    "a1ea77ea8f93f419256b6e66f29713f950d8d6e90442b608d880a48003b5eb72",
}


def app_inputs(work):
    return checked_inputs(work, JARS, APP)


def checked_inputs(work, jars, app):
    for name, expected in jars.items():
        with ZipFile(regular(work, name)) as z:
            members = sorted(z.namelist())
            check(len(members) == len(set(members)), "duplicate class entry")
            h = sha256()
            for n in members:
                h.update(n.encode() + b"\0" + sha256(z.read(n)).digest())
            check(h.hexdigest() == expected, "changed app class files " + name)
    return pinned(work, "compat.zip", app)


def link_r(base, resources, jars, out):
    # Soong's busybox R.jar contains zero IDs. Use its namespace and module
    # symbol list only. Every declaration and value comes from linked AAPT2.
    names = [p.relative_to(resources).as_posix() for p in (resources / "gen").rglob("*.java")]
    check(aggregate(resources, names) == "4789c800f2cc46466fee7d97e26b46ecc031b362d1f1a930de39c39869a657db",
          "linked R sources changed")
    txt = {}
    for p in jars:
        if p.name != "R.jar":
            continue
        packages = {n for n in classes(p) if n.endswith("/R")}
        if packages:
            package, = packages
            txt[package] = (p.parent.parent / "R.txt").relative_to(base).as_posix()
    check(len(txt) == 31 and aggregate(base, txt.values()) ==
          "eef37788afba7948d027c9243570c0349ffdc800e8b248f5bb4ea7e393eec79a", "library symbols changed")
    sources = []
    for name in sorted(txt):
        src = regular(resources, "gen/" + name + ".java").read_text()
        fields = {}
        for kind, body in re.findall(r"public static final class (\w+) \{(.*?)\n  }", src, re.S):
            for stmt, typ, key in re.findall(r"^    (public static final (int(?:\[\])?) (\w+)=[^;]+;)", body, re.M):
                fields[typ, kind, key] = stmt
        groups = defaultdict(list)
        for line in (base / txt[name]).read_text().splitlines():
            typ, kind, key, _ = line.split(maxsplit=3)
            groups[kind].append(fields[typ, kind, key])
        package = name[:-2].replace("/", ".")
        lines = ["package " + package + ";", "public final class R {"]
        for kind, declarations in groups.items():
            lines.extend(["public static final class " + kind + " {", *declarations, "}"])
        target = out / "src" / (name + ".java")
        target.parent.mkdir(parents=True)
        target.write_text("\n".join([*lines, "}"]))
        sources.append(target)
    return sources


def combine(jars, out, frozen):
    # Compile jars lack the service files carried by the full Soong module.
    # Stage real resources separately from executable code.
    names = set()
    with ZipFile(out / "inputs.jar", "x") as code, ZipFile(out / "data.zip", "x") as data:
        for path in jars:
            if path.name == "R.jar":
                continue
            with ZipFile(path) as z:
                for n in sorted(z.namelist()):
                    if n.endswith("/") or n == "META-INF/MANIFEST.MF":
                        continue
                    check(n not in names, "duplicate entry " + n)
                    names.add(n)
                    target = code if n.endswith(".class") else data
                    target.writestr(ZipInfo(n), z.read(n))
        for name, pin in PROVIDERS.items():
            entry = "META-INF/services/" + name
            check(entry not in names, "duplicate SPI")
            data.writestr(ZipInfo(entry), pinned(frozen, SPI + entry, pin).read_bytes())
        for f in sorted((out / "linked").rglob("*.class")):
            n = f.relative_to(out / "linked").as_posix()
            check(n not in names, "duplicate R")
            code.writestr(ZipInfo(n), f.read_bytes())


def toolchain(frozen, stock):
    sdk = pinned(frozen, "prebuilts/sdk/36/public/android.jar",
                 "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    core = pinned(sdk.parent, "core-for-system-modules.jar",
                  "4afd3df39082ca1ca32a1effeaff7971d878e75bd01a68a4205c105deec4c559")
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86"
    java = pinned(jdk, "bin/java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    javac = pinned(jdk, "bin/javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    pinned(jdk, "lib/modules", "4bddbec43a2fbf497528b9b0227a285e80c015c825921dc7a4181bdb4176ad36")
    r8 = pinned(stock, "host/linux-x86/framework/r8.jar",
                "2d2f525bac1c12f8f67fef2216d8333bb49333114a33820badc5d29ad7f42699")
    d8 = pinned(stock, "host/linux-x86/framework/d8.jar",
                "a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc")
    return sdk, core, java, javac, r8, d8


def verify(frozen, stock, work, resources):
    app = app_inputs(work)
    sdk, core, java, javac, r8, d8 = toolchain(frozen, stock)
    pinned(stock, "soong/module_bp_java_deps.json",
           "dad86d461b3349a9eb569a5d722ac69cad2f3d9cf3047a2e7c5aa3ff708e4718")
    base = stock / "soong/.intermediates"
    paths = resolve(base)
    check(aggregate(base, [p.relative_to(base).as_posix() for p in paths]) ==
          "ce5c3eb8cb4b7f9742124a6076388e3b1c03e62eb56ea249eb5bf2dcf449fdd2",
          "changed dependency set")
    jars = [p for p in paths if p.suffix == ".jar"]
    out = work / "runtime"
    out.mkdir(mode=0o700)
    opts = dict(cwd=out, check=True, timeout=150, env={"PATH": "/usr/bin:/bin",
                "HOME": str(out), "TMPDIR": str(out), "LC_ALL": "C.UTF-8"})
    vm = ["-XX:ActiveProcessorCount=4", "-XX:-UsePerfData", "-Djava.io.tmpdir=" + str(out)]
    sources = link_r(base, resources, jars, out)
    run([javac, "-J-Xmx512m", *("-J" + x for x in vm), "-source", "8", "-target", "8",
         "-proc:none", "-bootclasspath", sdk, "-cp", sdk, "-d", "linked", *sources], **opts)
    combine(jars, out, frozen)

    def tool(lib, name, *args):
        run([java, "-Xmx1100m", *vm, "-cp", lib, "com.android.tools.r8." + name, *args], **opts)

    relocated = work / "relocated.jar"
    trace = "tracereferences.TraceReferences"
    tool(r8, trace, "--keep-rules", "--lib", sdk, "--source", app,
         "--target", "inputs.jar", "--output", "direct.pro")
    pinned(HERE, "keep.pro", "8a6f72ee78c1e06e3ac6628d00542844a020d2a3eebafd2f08bd44f6bd149bd8")
    pinned(out, "direct.pro", "8577a0d9e8c15431f8d8f6430d4737c9223b4ff63a8cfbd9b388260dc9b27442")
    tool(r8, "R8", "--release", "--classfile", "--lib", sdk, "--lib", core,
         "--pg-conf", HERE / "keep.pro", "--pg-conf", "direct.pro", "--output", "subset.jar", relocated, "inputs.jar")
    own = classes(relocated)
    subset = classes(out / "subset.jar")
    check(own <= subset, "R8 lost app classes")
    dependencies = subset - own
    check((len(own), len(dependencies)) == (200, 2561), "unexpected classfile closure")
    with ZipFile(out / "subset.jar") as z, ZipFile(out / "libs.jar", "x") as libs:
        for name in sorted(dependencies):
            n = name + ".class"
            libs.writestr(ZipInfo(n), z.read(n))
    tool(d8, "D8", "--release", "--min-api", "36", "--lib", sdk,
         "--classpath", relocated, "--output", "deps.zip", "libs.jar")
    dep = out / "deps.zip"
    tool(r8, trace, "--check", "--lib", sdk,
         "--source", app, "--source", dep)
    app_inputs(work)
    pinned(out, "data.zip", "f58e416e69462b8dd18dcafde2a1afb03566c30c92d395e7bd30aabedd160e5e")
    boot, _ = baseline(stock, frozen)
    report = veridex(frozen, stock, boot, dep,
                     "fc6a36c1d176ba9ec8e5ef2f7d5651b55ccfc6e41c3e9f01199a8c00572e5e94",
                     "73af6d455c8cb864ec32264fcdd6dc9253d4e6a8fe0740174f4ab48ac47754b9")
    (out / "veridex.txt").write_text(report)
    defined = type_closure(app, dep, sdk)
    check(dependencies <= defined, "missing dependency definitions")
    with ZipFile(out / "data.zip") as z:
        for key in PROVIDERS:
            provider = z.read("META-INF/services/" + key).decode().strip().replace(".", "/")
            check(provider in defined, "provider missing")
    refs = re.findall(r"^#\d+: (\S+) (\S+) (\S+) use\(s\):", report, re.M)
    direct = [g for k, g, _ in refs if k == "Linking"]
    reflective = [(g, n) for k, g, n in refs if k == "Reflection"]
    restricted = [n for g, n in reflective if not g.startswith("sdk,") and g != "invalid"]
    check(len(direct) == 3031 and sum(g.startswith("sdk,") for g in direct) == 2720
          and direct.count("invalid") == 311, "unexpected linking evidence")
    check(len(reflective) == 34 and len(restricted) == 26 and
          ("sdk,test-api", "Landroid/os/SystemProperties;->getBoolean") in reflective
          and "android/os/SystemProperties" not in classes(sdk), "reflection findings changed")
    print(f"SDK 36 static linkage only: {len(defined)} dependency DEX classes. "
          "BLOCKED for packaging: 26 restricted reflective names, 3 invalid, "
          "SettingsThemeHelper uses non-public SystemProperties.")
    return "blocked-reflection"


def type_closure(app, dep, sdk):
    # TraceReferences omits annotation dependencies. Audit the full type tables too.
    own, own_refs = inventory(app)
    defined, dep_refs = inventory(dep)
    public = classes(sdk)
    check(not defined & (own | public) and not own & public, "duplicate DEX classes")
    metadata = {"dalvik/annotation/" + n for n in (
        "AnnotationDefault", "EnclosingClass", "EnclosingMethod", "InnerClass",
        "MemberClasses", "MethodParameters", "PermittedSubclasses", "Signature",
        "SourceDebugExtension", "Throws")}
    check(own_refs - own - defined - public == metadata and
          dep_refs - own - defined - public == metadata - {"dalvik/annotation/MethodParameters"},
          "unexpected unresolved DEX type")
    return defined


def inventory(dex):
    # Called only after the application and dependency archives match their pins.
    with ZipFile(dex) as z:
        check(z.namelist() == ["classes.dex"], "expected one DEX")
        data = z.read("classes.dex")
    check(data.startswith(b"dex\n039\0"), "unexpected DEX version")

    def u4(i):
        return unpack_from("<I", data, i)[0]

    types = []
    for index in range(u4(64)):
        string = u4(u4(68) + 4 * index)
        pos = u4(u4(60) + 4 * string)
        while data[pos] >= 128:
            pos += 1
        name = data[pos + 1:data.index(b"\0", pos + 1)].decode("ascii")
        types.append(name)
    result = set()
    for i in range(u4(96)):
        name = types[u4(u4(100) + 32 * i)]
        check(name.startswith("L") and name.endswith(";"), "invalid descriptor")
        result.add(name[1:-1])
    check(len(result) == u4(96), "duplicate class definitions")
    return result, {s[1:-1] for t in types if (s := t.lstrip("[")).startswith("L")}
