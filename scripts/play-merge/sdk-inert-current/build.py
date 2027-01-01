"""Rebuild an unsigned, disabled API 36 companion from a verified joint run."""
import argparse
import os
from pathlib import Path
import re
import runpy
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

BASE = Path(__file__).resolve().parents[1]
contract = runpy.run_path(str(BASE / "sdk-client-contract/contract.py"))
st = contract["st"]
inert = runpy.run_path(str(BASE / "sdk-inert/build.py"))
pin, entries, digest = (inert[k] for k in ("pinned", "entries", "digest"))
check = st.check
CODE = inert["CODE"]
FINAL = "5a961676e9bccf9caf09f05c300df99b67b60fb7b1074ae69c97404db07325ff"


def source_inputs(work, trial, out):
    for name, size, expected in (
        ("module/src", 62, "a9bf365ef91a96b97a4cfe75fcbdfdc94f763dcd56d1faf148022a37f70c6b8f"),
        ("creators", 15, "126086ecb4cb425a8f3896d41edc46a150b4b94c09d2de02dcc02d2b8309eb86"),
        ("sdk-safeparcel", 5, "df4f94576735bb7692bb8df999b9242e1053c4ae2e51f39d2c4d208aeb4dc7db"),
        ("sdk-java-base/system", 3, "83ca171bbdeb85944e93e09906df06c310f9cb715cc55b4b4c0d843c0916bdfb"),
    ):
        st.foundation["inventory"](work / name, size, expected)

    parcel = work.parent / "ref/generated/com/google"
    st.foundation["inventory"](parcel, 24, "f68f1b03f07bb74ea30c99f14d3fd916b5c1551326fab69f1f467877d06a4bd9")
    src = work / "module/src"
    binder = src / CODE.replace(".", "/") / "BinderGms2Gca.kt"
    text = st.replace(binder.read_text(), '    private val metadata = App.ctx().assets.open('
                      '"gmscompat_config").use { AssetCaps.read(it) }\n\n', '')
    # Preserve both authorization checks. No static initialization, old assets or cached answers.
    text = st.replace(text, "return metadata", "return Snapshot.read(ctx)", count=2)
    patched = st.write(out / binder.name, text)
    kotlin = sorted(set(src.rglob("*.kt")) - {binder}) + [patched]
    java = [p for p in sorted(src.rglob("*.java")) if p.name not in ("Caps.java", "AssetCaps.java")]
    for group in (parcel, work / "creators", work / "sdk-safeparcel", trial / "app"):
        java.extend(sorted(group.rglob("*.java")))
    for name in ["Snapshot.java", "PinnedHolder.java", "GmsCompatConfigParser.java"]:
        raw = (trial / "delivery" / name).read_text()
        java.append(st.write(out / name, st.replace(raw, "package " + st.PKG + ";", "package " + CODE + ";")))
    return kotlin, java


def compile_app(frozen, stock, work, trial, out):
    host = stock / "host/linux-x86"
    pre = frozen / "prebuilts"
    sdk = pin(pre / "sdk/36/public/android.jar", "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    aapt = pin(host / "bin/aapt2", "b1780a9109c450912a75cd3b6ff7e8eac9cb02533bd771f0bdc43762c38e9811")
    jdk = pre / "jdk/jdk21/linux-x86"
    env = dict(JAVA_HOME=str(jdk), TMPDIR=str(out), HOME=str(out), PATH="/usr/bin:/bin", LC_ALL="C.UTF-8")

    def run(*args):
        return subprocess.run(args, check=True, cwd=out, env=env, stdout=-1, timeout=120).stdout

    kt, java = source_inputs(work, trial, out)
    manifest = pin(BASE / "sdk-inert/AndroidManifest.xml",
                   "70f47997109472353469bb20ca201726d60c552004199a75e83edd1f6442502f")
    res = pin(work / "minimal/compiled.zip", "b708f58b51b4e0ff2a48b6b0ec88643561c0b394dd563ffb6afc93db8c8495b6")
    run(aapt, "link", "-I", sdk, "--java", "gen", "--custom-package", CODE,
        "--manifest", manifest, "-o", "linked.apk", res)
    java.append(pin(out / "gen/app/grapheneos/gmscompat/R.java",
                    "87bed4b9bf284ec351d8f16fe17aceaa76c57cf2318423682bf115bba68afbb8"))
    kotlin = frozen / "external/kotlinc"
    kc = pin(kotlin / "bin/kotlinc", "64d62a197fbec5f32f77c6724cce33ead4034b2ec3f873c056cde19fe00f324e")
    pin(kotlin / "lib/kotlin-compiler.jar", "cb2b7b0b82ad5b6ddc2e8c6c41c73e837a2b42e2abf64af64dda1b6173609790")
    std = pin(kotlin / "lib/kotlin-stdlib.jar", "65d12d85a3b865c160db9147851712a64b10dadd68b22eea22a95bf8a8670dca")
    anno = pin(pre / ("sdk/current/androidx/m2repository/androidx/annotation/annotation-jvm/"
                      "1.11.0-alpha01/annotation-jvm-1.11.0-alpha01.jar"),
               "0ede7cf06eb15210786f0dedd2a436906ec70f320749ccc12ffdbdfd342852b8")
    vm = ["-Xmx640m", "-XX:ActiveProcessorCount=2", "-XX:-UsePerfData", "-Djava.io.tmpdir=" + str(out)]
    opts = ["-J" + opt for opt in vm]
    cp = f"{sdk}:{anno}:{std}"
    run(kc, *opts, "-jvm-target", "17", "-no-jdk", "-no-reflect", "-no-stdlib",
        "-cp", cp, "-d", "kt", *kt, *java)
    run(jdk / "bin/javac", *opts, "-source", "17", "-target", "17", "-XDstringConcat=inline",
        "--system", work / "sdk-java-base/system", "-proc:none", "-sourcepath", "",
        "-cp", "kt:" + cp, "-d", "java", *java)
    with ZipFile(out / "app.jar", "x") as jar:
        for folder in (out / "java", out / "kt"):
            for file in sorted(folder.rglob("*.class")):
                jar.writestr(ZipInfo(str(file.relative_to(folder))), file.read_bytes())
    jarjar = pin(host / "framework/jarjar.jar", "e66d49ed38d39cb2f0ea74435b4d0250b79a807e68fb1d5960a37c5b3f1a6853")
    rules = pin(work / "module/jarjar-rules.txt", "5af971063667ea3a1ca27d310b8ee466cf84b907b9c4c7e861f1f20f804fa990")
    run(jdk / "bin/java", *vm, "-jar", jarjar, "process", rules, "app.jar", "relocated.jar")
    libs = pin(work / "closure/libs.jar", "7cbd4bdc0a8072a8bb400cbe523fd039715a703981629e1635072d42fc40c0eb")
    r8 = pin(pre / "r8/r8.jar", "c0bd33d6754d3402a6c4a197c44e3d39de0f6545a9c689d420f2c577e6cc7511")
    tools = [jdk / "bin/java", *vm, "-cp", r8]
    run(*tools, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
        "--output", "code.zip", "relocated.jar", libs)
    run(*tools, "com.android.tools.r8.tracereferences.TraceReferences", "--check",
        "--lib", sdk, "--source", "code.zip")
    return run, aapt


def inspect_dex(dex, disassembly):
    check(disassembly.count(b"Class descriptor  : ") == 238, "class inventory")
    check(not any(word in dex for word in (b"AssetCaps", b".StartupV1_", b".CapsV1",
                                           b"dalvik/system/DexClassLoader", b"assets/gmscompat_config")),
          "retired class or contract")
    names = {st.OLD + "." + n: st.OLD + "." + n + st.DESCRIPTOR for n in st.CHANGED}
    names[contract["LEGACY"]] = contract["DESCRIPTOR"]
    for old, new in names.items():
        check(new.encode() + b"\0" in dex and old.encode() + b"\0" not in dex, "descriptor mismatch")

    def order(method, *steps):
        needle = b"] " + CODE.encode() + b"." + method + b":("
        check(disassembly.count(needle) == 1, "method inventory")
        body = disassembly.split(needle)[1].split(b"      catches ", 1)[0]
        for step in steps:
            check(body.count(step) == 1, "unexpected call order in " + method.decode())
            body = body.split(step, 1)[1]

    order(b"SdkIdentity.enabled", b"const/4 v0, #int 0", b"SdkIdentity;.reviewedSnapshot:",
          b"SdkIdentity;.withinCaps:", b"return v0")
    role = b"RoleKt;.requireRole:"
    read = b"Snapshot;.read:"
    check(disassembly.count(read) == 2, "unexpected metadata path")
    order(b"BinderGms2Gca.connect", role, b"RoleKt;.checkProcessRole:", read, b"return-wide")
    order(b"BinderGms2Gca.connectGmsCore", role, b"BinderGms2Gca;.connect:", b"return-wide")
    order(b"BinderGms2Gca.requestConfigUpdate", role, read, b"return-wide")
    order(b"Snapshot.read", b"PinnedHolder;.readSnapshot:", b"#696e7fd320000021", b"return-wide")
    order(b"PinnedHolder.readSnapshot", b"PinnedHolder;.verifySnapshot:", b"GmsCompatConfigParser;.inspect:",
          b"PinnedHolder$Selection;.recheck:", b"return-object")


def negative_controls(dex, disassembly):
    for word in (st.DESCRIPTOR.encode(), contract["DESCRIPTOR"].encode(), b"RoleKt;.requireRole:",
                 b"#696e7fd320000021", b"PinnedHolder;.readSnapshot:", b"PinnedHolder$Selection;.recheck:",
                 b"GmsCompatConfigParser;.inspect:", b"SdkIdentity;.withinCaps:"):
        # Mutate only inspector inputs. Never generate a permissive APK.
        try:
            inspect_dex(dex.replace(word, b"!"), disassembly.replace(word, b"!"))
        except ValueError:
            continue
        raise ValueError("accepted altered descriptor or dispatch")
    print("Eight DEX and dispatch evidence mutations refused")


def check_links(frozen, stock, out):
    # The SDK core checker pins the old member count. Reuse its authenticated tools
    # and hierarchy check but resolve the new DEX against stock independently.
    import linked
    boot, _ = linked.baseline(stock, frozen)
    report = linked.veridex(frozen, stock, boot, out / "code.zip",
                           "40cd689ed34703e824ab18c80b5ac88c3661f217d25aef065362b4bd3e82be44",
                           "0779e0f25f3e14022f7451d5f140f1b634688791052a7a29d1b8c57a23ead2e0")
    links = re.findall(r"^#\d+: Linking (\S+) (\S+) use\(s\):", report, re.M)
    check(len(links) == 485 and report.count(": Reflection ") == 1 and
          "Reflection sdk,test-api Landroid/os/Build$VERSION;->SDK_INT " in report, "unexpected links")
    sdk = frozen / "prebuilts/sdk/36/public/android.jar"
    java = frozen / "prebuilts/jdk/jdk21/linux-x86/bin/java"
    parents = linked.hierarchy(java, sdk, dict(cwd=out, check=True, timeout=60, env=dict(
        PATH="/usr/bin:/bin", HOME=str(out), TMPDIR=str(out), LC_ALL="C.UTF-8")))
    with (stock / linked.FLAGS).open() as stream:
        public = {line.partition(",")[0] for line in stream if "public-api" in line.strip().split(",")[1:]}
    check("Landroid/os/Build$VERSION;->SDK_INT:I" in public, "unexpected reflection")
    inherited = 0
    for flags, member in links:
        if flags == "invalid":
            owner, tail = member[1:].split(";->")
            while owner in parents:
                owner = parents[owner]
                member = "L" + owner + ";->" + tail
                if member in public:
                    break
            inherited += 1
        else:
            check(flags in ("sdk,test-api", "sdk,core-platform-api,test-api"), "non-SDK reference")
        check(member in public, "unresolved member")
    check(inherited == 13, "changed inheritance count")
    print("485 public SDK links including 13 inherited members and one additional SDK_INT reflection")


def assemble(frozen, stock, joint, trial, out):
    out.mkdir(mode=0o700)
    run, aapt = compile_app(frozen, stock, joint / "work", trial, out)
    align = pin(stock / "host/linux-x86/bin/zipalign",
                "5bd0a7ac65cb4901058d9aaa49e88b905010338964c4e2ae00afdb39e5d8f2f8")
    dump = pin(frozen / "prebuilts/sdk/tools/linux/bin/dexdump",
               "cccd6b7473b8715672879672838a8e4cf1dfa8a0f008f432c7deb5c79cdce19d")
    resources = pin(out / "linked.apk", "0b57c44265116fe947998b1be4f41584033d5f28bb0a52486333d3aca867e006")
    payload = entries(resources.read_bytes())
    code = entries((out / "code.zip").read_bytes())
    check(code.keys() == {"classes.dex"}, "expected one DEX")
    payload.update(code)
    with ZipFile(out / "unaligned.apk", "x") as z:
        for name, blob in sorted(payload.items()):
            info = ZipInfo(name)
            info.external_attr = 0o100644 << 16
            z.writestr(info, blob)
    apk = "unsigned.apk"
    run(align, "4", "unaligned.apk", apk)
    run(align, "-c", "4", apk)
    data = (out / apk).read_bytes()
    check(entries(data) == payload and len(payload) == 6, "unexpected APK payload")
    inert["check_manifest"](run(aapt, "dump", "xmltree", apk, "--file", "AndroidManifest.xml"))
    check(run(aapt, "dump", "permissions", apk) == b"package: org.example.inertcore\n", "permissions")
    dex = code["classes.dex"]
    disassembly = run(dump, "-d", apk)
    inspect_dex(dex, disassembly)
    negative_controls(dex, disassembly)
    print("Unsigned APK", digest(data), "DEX", digest(dex), flush=True)
    return data


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "joint", "host", "catalog", "cache", "scratch"):
        cli.add_argument(name, type=Path)
    *inputs, scratch = [p.resolve(strict=True) for p in vars(cli.parse_args()).values()]
    frozen, stock, joint, host, catalog, cache = inputs
    if (scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077
            or any(scratch.is_relative_to(p) for p in [*inputs, BASE.parents[1]])):
        cli.error("private external scratch required")
    result = scratch / "inert-current-unsigned.apk"
    check(not result.is_symlink() and not result.exists(), "use fresh scratch")
    with TemporaryDirectory(dir=scratch) as temp:
        trial = Path(temp)
        contract["prepare"](frozen, stock, joint, trial)
        delivery = trial / "delivery"
        delivery.mkdir(mode=0o700)
        caps = st.dictionary.build(frozen, stock, host, catalog, cache, delivery)
        st.compile_both(frozen, stock, trial, caps, delivery)
        first = assemble(frozen, stock, joint, trial, trial / "first")
        second = assemble(frozen, stock, joint, trial, trial / "repeat")
        check(first == second and digest(first) == FINAL, "APK pin or reproducibility failure")
        check_links(frozen, stock, trial / "first")
        with result.open("xb") as f:
            f.write(first)
            os.fchmod(f.fileno(), 0o600)
        print("Two identical unsigned builds. Disabled application, no components, permissions or assets.")


if __name__ == "__main__":
    main()
