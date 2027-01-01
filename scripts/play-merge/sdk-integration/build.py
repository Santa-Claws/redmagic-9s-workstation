"""Rebuild checked SDK trials and package an isolated offline three-UID experiment."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
import shutil
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
COMP = HERE.parent / "sdk-components"
BASE = "org.redmagicworkstation.integrationtrial"
SERVER = "app.grapheneos.gmscompat"
PINS = {
    "receiver": "a7f41f480cf416f6c530ffe2244bb4ca4058a67233bee2ac03121ce5729642ef",
    "client": "e462e1942042887219bc273cc35c02ab293f8cd246a6dbc9c03ad97358fc26cb",
    "probe": "0869b917acb3537433a6dd5b8f71d21fb1e826e58a1a01698b419e5c579b259c",
}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def load(name, digest):
    src = HERE.parent / name / "build.py"
    check(sha256(src.read_bytes()).hexdigest() == digest, name)
    return runpy.run_path(str(src))


p = load("sdk-protocol-trial", "1c59cb71d579792248059dec22c4677aa13aa5ec1ef1bbd0cd1665fe4a3f1ec4")
c = load("sdk-components", "28564ce8b36d970e1640ee38d796f3a79fe8033a3170ee06d25f6bd5d2028b9c")
replace = p["replace"]


def receiver(stage, work, prior):
    p["receiver"](work / "module/src" / p["PACKAGE"], stage)
    for file in stage.glob("*.java"):
        file.write_text(file.read_text().replace(p["PAIR"], BASE))
    provider = stage / "RpcProvider.java"
    src = provider.read_text()
    src = replace(src, '|| "1".equals(method)', '|| "1".equals(method) || "trial.project".equals(method)')
    provider.write_text(replace(src, 'return Receipt.forClient(ctx, checked);',
        'if ("trial.project".equals(method)) return ProjectionCall.read(ctx, checked);\n'
        '        return Receipt.forClient(ctx, checked);'))
    for file in (prior / "GmsCompatConfigParser.java", prior / "PinnedHolder.java", COMP / "Projection.java"):
        (stage / file.name).write_text(file.read_text().replace(c["BASE"], SERVER))
    shutil.copyfile(HERE / "ProjectionCall.java", stage / "ProjectionCall.java")


def client(stage, probe):
    p["client"](stage)
    file = stage / "Run.java"
    proto = file.read_text().replace(p["PAIR"], BASE).replace("PROTOCOL_TRIAL", "INTEGRATION_TRIAL")
    if probe:
        proto = replace(proto, 'BASE + ".client").equals(getPackageName()', 'BASE + ".probe").equals(getPackageName()')
        start, end = proto.index("            IBinder first"), proto.index("        } catch (RemoteException |")
        file.write_text(proto[:start] + """
            if (!rejected(cr, "1", null, null, "RPC_PAIR")) return "FAIL_CLIENT";
            if (!rejected(cr, "trial.project", null, null, "RPC_PAIR")) return "FAIL_PROJECTION";
            if (!rejected(cr, "0", null, null, "RPC_ROLE")) return "FAIL_ROLE";
            return "DENIED";
        } catch (RuntimeException e) {
""" + proto[proto.index('            return "FAIL_TRANSPORT";', end):])
        return
    package = BASE + ".client"
    # Preserve the public PackageManager inventory and the batch and readback logic.
    code = (COMP / "Run.java").read_text().replace(c["BASE"], package)
    code = replace(code, "import static " + package + ".Projection.*;",
                   proto[proto.index("import android.app.Activity;"):proto.index("public final class Run")])
    fields = proto[proto.index("    private static final String BASE"):proto.index("    private final Handler")]
    methods = proto[proto.index("    private static boolean rejected"):proto.index("    private void finishTrial")]
    fields += """
    private static final String SELF = BASE + ".client";
    private static final int COUNT = 6;
    private static void check(boolean ok) { if (!ok) throw new SecurityException(); }
    private static String target(int i) {
        check(i >= 0 && i < COUNT);
        return SELF + ".Run$Slot" + i;
    }
"""
    code = replace(code, "    private volatile String", fields + "    private volatile String")
    code = code.replace("SOURCES.size()", "COUNT").replace("status = test(", "status = test(this, ")
    code = code[:code.index("    private String test(")] + methods + (HERE / "Client.java.in").read_text() + \
        code[code.index("    @Override public void dump"):]
    file.write_text(code.replace("COMPONENT_TRIAL", "INTEGRATION_TRIAL").replace('"HOLDER"', '"START"'))


def manifest(kind):
    factory = p["factory"]
    xml = factory["manifest"]("receiver" if kind == "receiver" else "client").replace(factory["BASE"], BASE)
    if kind == "receiver":
        return replace(xml, "</queries>", f'<package android:name="{BASE}.probe"/></queries>')
    if kind == "probe":
        return replace(xml, BASE + ".client", BASE + ".probe")
    xml = replace(xml, BASE + ".Run", BASE + ".client.Run")
    services = "".join(f'<service android:name=".Run$Slot{i}" android:exported="false" '
                       f'android:enabled="{str(i != 0).lower()}"/>' for i in range(6))
    return replace(xml, "</application>", services + "</application>")


def assemble(frozen, stock, work, prior, kind):
    sdk, _, java, javac, r8, d8 = p["toolchain"](frozen, stock)
    tools = frozen / "prebuilts/sdk"
    aapt, align = [p["pinned"](tools, n, h) for n, h in p["factory"]["PINS"].items()
                   if n.endswith(("aapt2", "zipalign"))]
    vm = ["-Xmx640m", "-XX:ActiveProcessorCount=3", "-XX:-UsePerfData"]
    flags = ["-J" + opt for opt in vm]
    stage = work / kind
    stage.mkdir()
    opts = dict(cwd=stage, check=True, timeout=90, env=dict(PATH="/usr/bin:/bin", LC_ALL="C.UTF-8",
                HOME=str(stage), TMPDIR=str(stage), JAVA_HOME=str(java.parent.parent)))
    wire = work / "startup-app" / p["PACKAGE"] / "wire"
    ipc = [wire / "IClientOfGmsCore2Gca.java", wire / "fileservice/IFileProxyService.java"]
    classes = stage / "classes"
    classes.mkdir()
    libs = []
    server = kind == "receiver"
    if server:
        receiver(stage, work, prior)
        # Compile the same provider response method against host-only fixtures.
        smoke = work / "projection-smoke"
        smoke.mkdir()
        shims = [HERE.parent / "parser" / (n + ".java") for n in ("Build", "SparseArray", "ArrayMap", "ArraySet")]
        run([javac, *flags, "--release", "17", "-proc:none", "-sourcepath", "", "-cp", sdk,
             "-d", smoke, *shims, HERE / "Smoke.java", HERE / "Bundle.java", "Projection.java",
             "ProjectionCall.java", "GmsCompatConfigParser.java"], **opts)
        run([java, *vm, "-cp", f"{smoke}:{sdk}", SERVER + ".Smoke"], **dict(opts, cwd=prior))
        kotlin = frozen / "external/kotlinc"
        run([kotlin / "bin/kotlinc", *flags, "-jvm-target", "17", "-no-jdk", "-no-reflect", "-no-stdlib",
             "-cp", f"{sdk}:{kotlin}/lib/kotlin-stdlib.jar", "-d", classes, *sorted(stage.glob("*.kt")),
             *sorted(stage.glob("*.java")), *ipc], **opts)
        libs.append(p["pinned"](work, "closure/deps.zip",
                    "872faf8da7cc0fb78c58798a28f9fb2f70b2ad489d402a959a837ffeea87024b"))
    else:
        client(stage, kind == "probe")
    run([javac, *flags, "--release", "17", "-proc:none", "-sourcepath", "", "-cp", f"{sdk}:{classes}",
         "-d", classes, *sorted(stage.glob("*.java")), *ipc], **opts)
    run([java, *vm, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
         "--output", "trial.zip", *sorted(classes.rglob("*.class")), *libs], **opts)
    run([java, *vm, "-cp", r8, "com.android.tools.r8.tracereferences.TraceReferences",
         "--check", "--lib", sdk, "--source", "trial.zip"], **opts)
    with ZipFile(stage / "trial.zip") as z:
        check(z.namelist() == ["classes.dex"], "DEX inventory")
        dex = z.read("classes.dex")
    check(all(x in dex for x in (b"trial.project", b"IClientOfGmsCore2Gca", b"noteBinderUse"))
          and not any(x in dex for x in (b"IGms2Gca", b"startService", b"loadLibrary", b"Ljava/net/",
                                         b"setApplicationEnabledSetting", b"setComponentEnabledSetting\0"))
          and (b"setComponentEnabledSettings" in dex) == (kind == "client")
          and (b"getVerifiedSigningInfo" in dex) == server
          and (b"GmsCompatConfigParser" in dex) == server, "unexpected DEX operations")
    (stage / "AndroidManifest.xml").write_text(manifest(kind))
    run([aapt, "link", "-I", sdk, "--manifest", "AndroidManifest.xml", "-o", "raw.apk"], **opts)
    tree = run([aapt, "dump", "xmltree", "raw.apk", "--file", "AndroidManifest.xml"],
               stdout=-1, text=True, **opts).stdout
    entries = ["manifest", "uses-sdk", "queries", "package"]
    entries += ["package", "application", "provider"] if server else ["application", "activity"]
    services = 6 if kind == "client" else 0
    check(re.findall(r"^ *E: ([^ ]+)", tree, re.M) == entries + ["service"] * services
          and re.findall(r"android:exported\(.*?\)=(\w+)", tree) == ["true"] + ["false"] * services
          and "permission" not in tree.lower().replace("granturipermissions", "")
          and f'package="{BASE}.{kind}"' in tree, "manifest surface")
    payload = {"classes.dex": dex}
    if server:
        payload["assets/holder.bin"] = (prior / "holder.apk").read_bytes()
    with ZipFile(stage / "raw.apk", "a") as z:
        for name, value in payload.items():
            z.writestr(ZipInfo(name), value)
    apk = work / (kind + "-unsigned.apk")
    run([align, "4", "raw.apk", apk], **opts)
    run([align, "-c", "4", apk], **opts)
    with ZipFile(apk) as z:
        check(sorted(z.namelist()) == sorted(["AndroidManifest.xml", "resources.arsc", *payload])
              and all(z.read(k) == v for k, v in payload.items()), "payload inventory")
    digest = sha256(apk.read_bytes()).hexdigest()
    print(kind, digest, flush=True)
    return apk, digest


def build(frozen, stock, joint, catalog, cache, out):
    companion, = joint.glob("companion.*")
    p["factory"]["framework"](joint / "overlay/tree")
    with TemporaryDirectory() as tmp:
        ref, work, prior = (Path(tmp).resolve() / d for d in ("ref", "work", "prior"))
        for d in (ref, work, prior):
            d.mkdir()
        check(":" not in str(work), "classpath separator")
        checked = c["build"](frozen, stock, joint, catalog, cache, prior)
        check(sha256(checked).hexdigest() == c["EXPECTED"], "self-only replay")
        p["runner"].observer(frozen, stock, joint, companion, ref, 7)
        p["runner"].build(frozen, stock, joint, ref, work, p["protocol"], 7)
        p["protocol"].validate(frozen, stock, companion, work)
        outputs = {k: assemble(frozen, stock, work, prior, k) for k in ("receiver", "client", "probe")}
        check({k: digest for k, (_, digest) in outputs.items()} == PINS, "unsigned digests")
        out.mkdir(mode=0o700)
        for apk, _ in outputs.values():
            shutil.copyfile(apk, out / apk.name)


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "joint7", "catalog", "cache", "out"):
        cli.add_argument(name, type=Path)
    *args, out = vars(cli.parse_args()).values()
    check(not out.exists() and not out.is_symlink() and not out.resolve().is_relative_to(HERE.parents[2]),
          "choose a fresh private output")
    check(all(":" not in str(v) for v in args), "classpath separator")
    build(*(v.resolve(strict=True) for v in args), out.resolve())
