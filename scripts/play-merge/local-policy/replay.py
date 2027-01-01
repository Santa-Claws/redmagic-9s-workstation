"""Compare a host-only policy model to the pinned Android parser. Produce no installable output."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sdk-runtime"))
from runtime import aggregate, check, digest, pinned, regular, toolchain
from audit import inventory

G = "com/android/internal/gmscompat"
F = "app/grapheneos/gmscompat"
FRAMEWORK = {
    6: "0c80aec64d50985dbb6dfac90168532de8470beec6ac5dd196dcc50e0e679940",
    7: "d1d499f9b6ebd9a41c1aa6c5ef6043af8d96bd8b673e808510dd99a372e63ace",
}
CP = {
    "frameworks/base/framework-minus-apex/android_common/combined/framework.jar":
        "91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4",
    "packages/modules/Bluetooth/framework/framework-bluetooth.impl/android_common_apex36/combined/framework-bluetooth.jar":
        "65538555b337fc88e8d3724d0beb3cfcc5f29b6cc0b7b527d3200941897673ae",
    "packages/modules/Nfc/framework/framework-nfc.impl/android_common_apex36/combined/framework-nfc.jar":
        "ffc3ea2c6415d83817c4d0afef3c8deb74c5e03e2ded01c285de9c7f2b348e9f",
    "packages/modules/Wifi/framework/framework-wifi.impl/android_common_apex31/combined/framework-wifi.jar":
        "789487bfe7b0836307bf57c2f21cea9e43d0264bac5df71a1f8453c31fa3035d",
    "packages/modules/Permission/framework-s/framework-permission-s.impl/android_common_apex31/combined/framework-permission-s.jar":
        "e76b7fc025031c222258b0608fa3be9ec50f19e4ca75e7e46d90b7b0c97904c0",
}
MODEL = "68984c345cf7f0e154556a40f052a32d532baa078c65ac281f5e287ed9cc70e3"
BYTECODE = "216b0148c3e3535c4fd3d5cedad20c11f1766a5388215852afe469bd70aec54e"
DEX = "188c46d06aaead3a3ab839704ee130380904015b502d04f60925a7050a0814dc"


def checked_tree(root, pin):
    names = []
    for p in root.rglob("*"):
        check(not p.is_symlink(), "link in class path")
        if not p.is_dir():
            names.append(str(p.relative_to(root)))
    check(aggregate(root, names) == pin, "class path changed")
    return root


def verify(frozen, stock, build, work):
    revision = inventory(frozen, build / "overlay")[0]
    check(revision in FRAMEWORK, "unknown framework")
    app = build / "overlay/tree/packages/apps/GmsCompat"
    parser = pinned(app, "src/" + F + "/GmsCompatConfigParser.java",
                    "cd7b24689f8c2c98d2cfed1dc161464556f6a7507e490db8c476d22e446c56a7")
    asset = pinned(app, "assets/gmscompat_config",
                   "e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244")
    classes = checked_tree(build / "classes", FRAMEWORK[revision])
    patch = checked_tree(build / "base", "78717056fb3195790dd9fee90a624be7e09a9d3bcad4d5443b21986f77d2a059")
    base = stock / "soong/.intermediates"
    system = base / "libcore/core-all-system-modules/android_common/system"
    pinned(system, "lib/modules", "e887a8f9a749744c35d1db23b8f06f73071a40da4550a48e1c4af7894bbbd81b")
    jars = [pinned(base, n, pin) for n, pin in CP.items()]
    sdk, _, java, javac, r8, d8 = toolchain(frozen, stock)
    jdk = frozen / "prebuilts/jdk/jdk25/linux-x86"
    j = pinned(jdk, "bin/java", "48880bfbbd7c37c7f89c27eeef9a6d22a8be37e071accf39fafad0f0cec9d968")
    cc = pinned(jdk, "bin/javac", "39ae135fc81306d07752c67fb9a4c38250976405510a170f7c328269a869603b")
    pinned(jdk, "lib/modules", "d3f9a1d97c8f883cafdc9f66b140c614a7a0e27bb635fd706c2e5100e2815336")
    opts = dict(cwd=work, env={"PATH": "/usr/bin:/bin", "HOME": str(work), "TMPDIR": str(work), "LC_ALL": "C.UTF-8"},
                check=True, timeout=90)
    opts_vm = ["-XX:ActiveProcessorCount=2", "-XX:-UsePerfData", "-Xmx512m", "-Djava.io.tmpdir=" + str(work)]
    opts_cc = ["-J" + o for o in opts_vm] + ["-proc:none", "-sourcepath", ""]
    cp = ":".join(map(str, [classes, *jars]))
    parser_files = ["ArrayMap", "ArraySet", "Build", "Context", "Log", "ParserTest", "PublicApi", "SparseArray"]
    fixtures = [regular(HERE.parent / "parser", name + ".java") for name in parser_files]
    run([cc, *opts_cc, "-cp", cp, "-d", "host", *fixtures, parser, HERE / "Emit.java"], **opts)
    run([j, *opts_vm, "-cp", "host:" + cp, "PublicApi", asset], **opts)
    host = [j, *opts_vm, "-cp", "api:host:" + cp]
    run([*host, F.replace("/", ".") + ".ParserTest", asset], **opts)
    source = work / "ReviewedPolicy.java"
    with source.open("xb") as stream:
        run([*host, F.replace("/", ".") + ".Emit", asset], stdout=stream, **opts)
    check(digest(source) == MODEL, "generated source changed")
    # Neither host shims nor generated method-name fixtures are visible to the Android compiler.
    run([javac, *opts_cc, "-source", "17", "-target", "17", "-XDstringConcat=inline", "--system", system,
         "--patch-module", "java.base=" + str(patch), "-cp", cp, "-d", "platform", source], **opts)
    model = pinned(work / "platform", G + "/ReviewedPolicy.class", BYTECODE)
    run([cc, *opts_cc, "-cp", "platform:host:" + cp, "-d", "host", HERE / "Compare.java"], **opts)
    run([j, *opts_vm, "-cp", "platform:api:host:" + cp, G.replace("/", ".") + ".Compare", asset, "platform"], **opts)
    run([java, *opts_vm, "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
         "--lib", sdk, "--output", "model.zip", model], **opts)
    with ZipFile(work / "model.zip") as dex:
        check(dex.namelist() == ["classes.dex"] and sha256(dex.read("classes.dex")).hexdigest() == DEX,
              "unexpected DEX")
    with ZipFile(work / "target.jar", "x") as target:
        for name in ("GmsCompatConfig", "flags/GmsFlag", "StubDef"):
            entry = G + "/" + name + ".class"
            target.write(regular(classes, entry), entry)
    run([java, *opts_vm, "-cp", r8, "com.android.tools.r8.tracereferences.TraceReferences", "--check",
         "--lib", sdk, "--target", "target.jar", "--source", "model.zip"], **opts)
    print(f"Revision {revision} model verified against SDK 36 and three framework types. No runtime policy.")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    for key in ("frozen", "stock", "build"):
        cli.add_argument(key, type=lambda arg: Path(arg).resolve(strict=True))
    args = cli.parse_args()
    with TemporaryDirectory() as temp:
        verify(args.frozen, args.stock, args.build, Path(temp).resolve(strict=True))
