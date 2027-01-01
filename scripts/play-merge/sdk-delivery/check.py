"""SDK 36 installed-holder selection. Host verification only, no installable artifacts."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import runpy
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
PKG = "org.redmagicworkstation.holderparser"


def pin(p, digest):
    if sha256(p.read_bytes()).hexdigest() != digest:
        raise ValueError("changed " + p.name)
    return p


def generate():
    raw = pin(BASE / "sdk-holder/PinnedHolder.java",
              "bf3bfe9966869f305c49d4adedd1070deaea44eb0817681b4a3b5f6b64ec7c42").read_text()
    # One shared metadata check for the installed and archived APKs.
    prefix, remainder = raw.split("        long flags = ")
    flags, remainder = remainder.split("        PackageInfo info = ")
    query, remainder = remainder.split("        require(info != null")
    validation, remainder = remainder.split("    private static byte[] payload")
    payload, remainder = remainder.split("    // The caller never supplies")
    cache = remainder[remainder.index("        File file = File.createTempFile"):].removesuffix("}\n")
    source = prefix + "        PackageInfo info = " + query.replace("of(flags)", "of(FLAGS)")
    source += "        metadata(info);\n        require(verified.signersMatchExactly(info.signingInfo));\n    }\n"
    source += "    private static final long FLAGS = " + flags
    source += "    private static void metadata(PackageInfo info) throws Exception {\n"
    source += "        require(info != null" + validation.replace(
        "        require(verified.signersMatchExactly(info.signingInfo));\n", "")
    source += "    private static byte[] payload" + payload
    source += "    private static byte[] verifySnapshot(Context ctx, byte[] apk) throws Exception {\n" + cache
    source = source.replace("org.redmagicworkstation.holdercheck", PKG)
    source = source.replace("offline v179", "installed v179")
    return source + (HERE / "Installed.java.in").read_text()


def test(frozen, stock, build, catalog, cache, tmp):
    opts = dict(cwd=tmp, check=True, timeout=90, env=dict(PATH="/usr/bin:/bin", HOME=str(tmp),
                TMPDIR=str(tmp), LC_ALL="C.UTF-8", JAVA_TOOL_OPTIONS="-Xmx384m -XX:ActiveProcessorCount=2"))
    pre = frozen / "prebuilts"
    tools = pre / "sdk/tools/linux"
    j = pre / "jdk/jdk21/linux-x86/bin"
    sdk = pin(pre / "sdk/36/public/android.jar",
              "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    sig = pin(tools / "lib/apksigner.jar", "9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9")
    verify = pin(BASE / "config-candidate/check.py",
                 "b6263f5236b35b619f77b67f6d68ed1fd707bb803f137a52ec9ee56fe1a896c8")
    run([sys.executable, "-IB", verify, catalog, cache, tools, pre / "jdk/jdk25/linux-x86/bin"], **opts)
    parser = runpy.run_path(str(pin(BASE / "sdk-holder-parser/build.py",
                         "52c121097ee89fb0dfdde50fd7e1da5faaed5ae06b7767340990b58e2730f2b3")))
    source, names = parser["replay"](frozen, stock, build, tmp, opts)
    (tmp / parser["PARSER"]).write_text(parser["adapt"](build / "overlay/tree", source, names))
    (tmp / "PinnedHolder.java").write_text(generate())
    compile_java = [j / "javac", "--release", "17", "-proc:none", "-sourcepath", ""]
    run([*compile_java, "-d", "app", "-cp", sdk, "PinnedHolder.java", parser["PARSER"]], **opts)
    pins = runpy.run_path(str(pin(BASE / "sdk-identity-trial/build.py",
                         "1592aa4899486039b3995246ad281f863f021ad540c75d7194c29db3114c345e")))["PINS"]
    r8 = pin(pre / "r8/r8.jar", pins["../r8/r8.jar"])
    vm = [j / "java", "-cp", r8]
    run([*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
         "--output", "delivery.zip", *sorted((tmp / "app").rglob("*.class"))], **opts)
    run([*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check",
         "--lib", sdk, "--source", "delivery.zip"], **opts)
    with ZipFile(tmp / "delivery.zip") as z:
        dex = z.read("classes.dex")
        if z.namelist() != ["classes.dex"] or any(x in dex for x in
                (b"holder.bin", b"ClassLoader", b"Ljava/lang/reflect/", b"apksig", b"Landroid/util/Log;")):
            raise ValueError("unexpected DEX contents")
    digest = sha256(dex).hexdigest()
    if digest != "863677764827ef87852f7931ea47b9c6b11bd8b0f68069135e6c68b1e9dd6f5e":
        raise ValueError("unexpected delivery DEX")
    print("Delivery DEX", digest, flush=True)
    fixture = []
    for block in (HERE / "Framework.java.in").read_text().split("// FILE ")[1:]:
        name, body = block.split("\n", 1)
        if not name.isascii() or not name.endswith(".java") or not name[:-5].isalpha():
            raise ValueError("fixture name")
        (tmp / name).write_text(body)
        fixture.append(name)
    shims = [BASE / "parser" / (n + ".java") for n in ("Build", "ArrayMap", "ArraySet")]
    probe = pin(BASE / "sdk-holder-parser/Probe.java",
                "6e4c2131e00dd45766b0dbc99946de424215e156a93b40ebb0ea75b563864c07")
    run([*compile_java, "-cp", f"app:{sig}:{sdk}", "-d", "test", *shims, *fixture, probe,
         HERE / "Smoke.java"], **opts)
    run([j / "java", "-cp", f"test:app:{sig}:{sdk}", PKG + ".Smoke"], **opts)


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("frozen", "stock", "build", "catalog", "cache", "scratch"):
        cli.add_argument(arg, type=Path)
    *args, scratch = [p.resolve(strict=True) for p in vars(cli.parse_args()).values()]
    if (scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077
            or any(scratch.is_relative_to(p) for p in [*args, HERE.parents[2]])):
        cli.error("use private external scratch")
    with TemporaryDirectory(dir=scratch) as tmp:
        test(*args, Path(tmp))
