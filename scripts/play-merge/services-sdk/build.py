"""Build and verify a disabled, SDK-only pair of 1011 service interfaces outside the checkout."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wire1011 as abi

check, pinned = abi.check, abi.pinned
package = abi.path(abi.APP)
SERVICES = {
    "GmsCompatService": "557440036ef994cb6e0411a512fec2d8253d2cc57666c08c607d9d06fb3b2af6",
    "GmsClientCompatService": "7da7249f3de605a85fac9f880ec2273ba72736b1d68cb28917068db308e363ce",
}
DELIVERY = {
    "Snapshot": "c2f5291eb58ae6cd0a766c1e6341b2186d338b01df4d1d2c4fbc614abc1eed4f",
    "PinnedHolder": "272b85aeefe514d61141b78f981227a8a190526525ee14ae7314697d1ba9783c",
    "GmsCompatConfigParser": "fbd5d586bec67cbbbec9c69f9cfdc71bb2a6d29f2dabbf506f764b6391909821",
}


def sources(work, donor, delivery, dest):
    pinned(delivery / "179", abi.HOLDER)
    receiver = dest / "receiver" / package
    for name, digest in DELIVERY.items():
        source = pinned(delivery / (name + ".java"), digest).read_text()
        old = "package org.redmagicworkstation.holderparser;"
        check(source.count(old) == 1, "delivery package")
        abi.write(receiver / (name + ".java"), source.replace(old, "package " + abi.APP + ";"))
    identity = pinned(work / "module/src" / package / "SdkIdentity.java",
                      "e1ba412affe1c32073049b0a04338a0e3598951394952506b835d38a0e26cb98")
    # Preserve the always-disabled role gate, including the historical review limits.
    abi.write(receiver / identity.name, identity.read_text())
    for name, digest in SERVICES.items():
        original = pinned(donor / "src" / package / (name + ".java"), digest).read_text()
        check("public class " + name + " extends Service" in original, "upstream service")
    for name in (*SERVICES, "Request"):
        file = HERE / (name + ".java")
        abi.write(receiver / file.name, file.read_text())


def make(frozen, stock, work, donor, delivery, dest):
    dest.mkdir(mode=0o700)
    pre = frozen / "prebuilts"
    helper = pinned(HERE.parent / "sdk-identity-trial/build.py",
                    "1592aa4899486039b3995246ad281f863f021ad540c75d7194c29db3114c345e")
    sdk, aapt, align, r8 = [pinned(pre / "sdk" / name, digest)
                             for name, digest in run_path(str(helper))["PINS"].items()]
    aidl = pinned(stock / "host/linux-x86/bin/aidl",
                  "2f7c4260143406ab7feb9cf7e27fd6746f512b71250d30e76d271a9f0dcf6324")
    j = pre / "jdk/jdk21/linux-x86/bin"
    java = pinned(j / "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    javac = pinned(j / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    java_base = work / "sdk-java-base/system"
    inert = run_path(str(HERE.parent / "sdk-inert-current/build.py"))
    inert["st"].foundation["inventory"](java_base, 3,
        "83ca171bbdeb85944e93e09906df06c310f9cb715cc55b4b4c0d843c0916bdfb")
    vm = [java, "-Xmx640m", "-XX:ActiveProcessorCount=3", "-cp", r8]
    env = dict(PATH="/usr/bin:/bin", TMPDIR=str(dest), HOME=str(dest), LC_ALL="C.UTF-8")

    def invoke(*args):
        return subprocess.run(args, cwd=dest, env=env, stdout=subprocess.PIPE, check=True,
                              stdin=subprocess.DEVNULL, timeout=120).stdout

    abi.prepare(donor, dest, invoke, aidl)
    sources(work, donor, delivery, dest)
    for role in abi.SIDE:
        compilation = dest / (role + "-classes")
        files = sorted((dest / role).rglob("*.java"))
        check(len(files) == (9 if role == "receiver" else 2), "unexpected inputs")
        invoke(javac, "-J-Xmx512m", "-source", "17", "-target", "17", "-XDstringConcat=inline",
               "--system", java_base, "-proc:none", "-sourcepath", "", "-cp", sdk, "-d", compilation,
               *files)
        with ZipFile(dest / (role + ".jar"), "x") as jar:
            for file in sorted(compilation.rglob("*.class")):
                jar.writestr(ZipInfo(str(file.relative_to(compilation))), file.read_bytes())
        invoke(*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
               "--output", role + ".zip", role + ".jar")
        invoke(*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check", "--lib", sdk,
               "--source", role + ".zip")
    invoke(aapt, "link", "-I", sdk, "--manifest", HERE / "AndroidManifest.xml", "-o", "linked.apk")
    with ZipFile(dest / "linked.apk") as link, ZipFile(dest / "receiver.zip") as code:
        check(set(link.namelist()) == {"AndroidManifest.xml", "resources.arsc"}
              and code.namelist() == ["classes.dex"], "unexpected entries")
        with ZipFile(dest / "unsigned.apk", "x") as apk:
            for source in (link, code):
                for name in sorted(source.namelist()):
                    apk.writestr(ZipInfo(name), source.read(name))
    invoke(align, "-p", "4", "unsigned.apk", "review.apk")
    invoke(align, "-c", "-p", "4", "review.apk")
    tree = invoke(aapt, "dump", "xmltree", "review.apk", "--file", "AndroidManifest.xml")
    (dest / "tree.txt").write_bytes(tree)
    print("APK", sha256((dest / "review.apk").read_bytes()).hexdigest(),
          "tree", sha256(tree).hexdigest(), flush=True)
    return (dest / "review.apk").read_bytes()


def exercise(frozen, deps, scratch, build, *tests):
    sys.path.insert(0, str(HERE.parents[1] / "android-lab"))
    import host
    for test in tests:
        def stage(out):
            n = 0
            for role in abi.SIDE:
                root = build / role
                for file in sorted(root.rglob("*.java")):
                    if test == "ExchangeTest" and file.stem in {*DELIVERY, "SdkIdentity"}:
                        continue
                    abi.write(out / file.relative_to(root), file.read_text())
                    n += 1
            check(n == (7 if test == "ExchangeTest" else 11), "wrong fixture sources")
            abi.write(out / package / (test + ".java"), (HERE / (test + ".java.in")).read_text())

        host.run(frozen, deps, scratch, stage, abi.APP + "." + test)


# The output pins are closed over the API 36 toolchain, all production sources and the manifest.
OUTPUTS = {
    "caller": ("c41504f1207d6a301a00fce70410d2992015afce80607aaab56f7354d77a5fa1", 8),
    "receiver": ("058118f9b62cf871d653ffe661601e97cc2c3a069e106d83e148c78e3d6d22e8", 22),
}
APK = "8ff151492fc8e1f202f849792b99e665ca61591ef098f63fcbc1f801748c372c"
TREE = "f5e349e770648fff624f4bf415c70b7a58cdfb032695d11b8b2bb11568daff9b"


def code(role, dex):
    digest, count = OUTPUTS[role]
    check(sha256(dex).hexdigest() == digest, "review DEX change")
    check(dex.startswith(b"dex\n") and int.from_bytes(dex[96:100], "little") == count, "classes")
    for name in (abi.MAIN, abi.CLIENT):
        check(abi.descriptor(name).encode() + b"\0" in dex, "wire name")
    for marker in (b".StartupV", b"ExchangeTest", b"ClosedTest", b"dalvik/system/DexClassLoader",
                   b"setComponentEnabledSetting", b"android/os/ServiceManager",
                   b"android/app/compat/gms", b"Landroid/content/ContentProvider;"):
        check(marker not in dex, "unexpected code")
    if role == "receiver":
        check(abi.SIDE["caller"].replace(".", "/").encode() not in dex, "caller leaked")
        check(all(name in dex for name in (b"enforceNoDataAvail", b"hasFileDescriptors",
                  b"enforceInterface", b"getCallingUid", b"readSnapshot")), "missing guards")


def inspect(build):
    pinned(build / "tree.txt", TREE)
    with ZipFile(pinned(build / "review.apk", APK)) as apk:
        check(sorted(apk.namelist()) == ["AndroidManifest.xml", "classes.dex", "resources.arsc"],
              "unexpected APK payload")
        code("receiver", apk.read("classes.dex"))
    with ZipFile(build / "caller.zip") as jar:
        check(jar.namelist() == ["classes.dex"], "caller inventory")
        code("caller", jar.read("classes.dex"))


def prepare(frozen, stock, host, catalog, cache, root):
    inert = run_path(str(pinned(HERE.parent / "sdk-inert-current/build.py",
             "1ce0a1239dc9f70cdf3ff0afa9679f1c7ea91bc5a91fe65acca36f997298b643")))
    delivery = root / "delivery"
    delivery.mkdir(mode=0o700)
    caps = inert["st"].dictionary.build(frozen, stock, host, catalog, cache, delivery)
    return delivery, caps


def replay(frozen, stock, work, donor, host, deps, catalog, cache, root):
    delivery, _ = prepare(frozen, stock, host, catalog, cache, root)
    for name in ("first", "second"):
        build = root / name
        make(frozen, stock, work, donor, delivery, build)
        inspect(build)
    exercise(frozen, deps, root, build, "ClosedTest", "ExchangeTest")
    print("PASS. Two equal SDK builds, private 1011-derived descriptors, closed services, no install.")


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "work", "donor", "host", "deps", "catalog", "cache", "scratch"):
        cli.add_argument(name, type=Path)
    *inputs, scratch = [p.resolve(strict=True) for p in vars(cli.parse_args()).values()]
    if (scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077
            or any(scratch.is_relative_to(p) for p in [*inputs, HERE.parents[2]])):
        cli.error("private external scratch required")
    with TemporaryDirectory(dir=scratch) as temp:
        replay(*inputs, Path(temp))


if __name__ == "__main__":
    main()
