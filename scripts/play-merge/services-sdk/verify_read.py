"""Replay strict 1011-derived client reads offline with no APK delivery."""
from argparse import ArgumentParser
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
sys.path.insert(0, str(HERE.parents[1] / "android-lab"))
import host
import wire1011 as wire

check = wire.check
pinned = wire.pinned
receiver = run_path(str(pinned(HERE / "build.py",
    "68def790a166ced8a94cec23eb5d64d5247397bcc2067218f8f7351815b1eee7")))
PKG = wire.SIDE["caller"]
SIDE = wire.path(PKG)
APP = wire.path(wire.APP)


def populate(build, delivery, dest):
    source = pinned(delivery / "Caps.java",
                    "9bea3eb53b9803b41334606109a30c74d44cd3f7eb132c465f249ddc11fabc46")
    text = source.read_text()
    old = "package org.redmagicworkstation.holderparser;"
    check(text.count(old) == 1, "wrong dictionary")
    wire.write(dest / SIDE / source.name, text.replace(old, "package " + PKG + ";"))
    wire.write(dest / SIDE / "BoundRead.java", (HERE / "BoundRead.java").read_text())
    for name in (wire.MAIN, wire.CLIENT):
        file = SIDE / (name + ".java")
        wire.write(dest / file, (build / "caller" / file).read_text())


def exercise(frozen, deps, tmp, build, delivery):
    def stage(out):
        populate(build, delivery, out)
        for name in ["Request", "GmsCompatService", "GmsClientCompatService",
                     "wire/" + wire.MAIN, "wire/" + wire.CLIENT]:
            file = APP / (name + ".java")
            wire.write(out / file, (build / "receiver" / file).read_text())
        for folder, name in [(APP, "ExchangeTest"), (APP, "Harness"), (SIDE, "ReadTest")]:
            wire.write(out / folder / (name + ".java"), (HERE / (name + ".java.in")).read_text())

    host.run(frozen, deps, tmp, stage, PKG + ".ReadTest")


def dex_client(frozen, work, root, expected_files):
    src, dest = root / "src", root / "classes"
    pre = frozen / "prebuilts"
    helper = pinned(HERE.parent / "sdk-identity-trial/build.py",
                    "1592aa4899486039b3995246ad281f863f021ad540c75d7194c29db3114c345e")
    sdk, _, _, r8 = [pinned(pre / "sdk" / name, digest)
                      for name, digest in run_path(str(helper))["PINS"].items()]
    j = pre / "jdk/jdk21/linux-x86/bin"
    vm = [j / "java", "-Xmx512m", "-XX:ActiveProcessorCount=2", "-cp", r8]
    env = dict(PATH="/usr/bin:/bin", TMPDIR=str(root), HOME=str(root), LC_ALL="C.UTF-8")

    def run(*cmd):
        subprocess.run(cmd, cwd=root, env=env, stdin=subprocess.DEVNULL, check=True, timeout=100)

    # make() already checked both JDK binaries and the SDK-only module image.
    files = sorted(src.rglob("*.java"))
    check(len(files) == expected_files, "unexpected client sources")
    run(j / "javac", "-J-Xmx384m", "-proc:none", "--system", work / "sdk-java-base/system",
        "-XDstringConcat=inline", "-source", "17", "-target", "17", "-cp", sdk, "-sourcepath", "",
        "-d", dest, *files)
    with ZipFile(root / "review.jar", "x") as jar:
        for file in sorted(dest.rglob("*.class")):
            jar.writestr(ZipInfo(str(file.relative_to(dest))), file.read_bytes())
    run(*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
        "--output", "review.zip", "review.jar")
    run(*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check", "--lib", sdk,
        "--source", "review.zip")
    with ZipFile(root / "review.zip") as z:
        check(z.namelist() == ["classes.dex"], "unexpected entries")
        return z.read("classes.dex")


def compile_client(frozen, work, build, delivery, root):
    populate(build, delivery, root / "src")
    dex = dex_client(frozen, work, root, 4)
    check(sha256(dex).hexdigest() == "b4601e08c3234d66fd269dd55724fffabf912fbebbfee688fd8baeb447ba61dc",
          "caller DEX drift")
    check(int.from_bytes(dex[96:100], "little") == 16, "caller DEX inventory")
    check(all(x in dex for x in (b"hasFileDescriptors", b"enforceNoDataAvail", b"linkToDeath",
              b"unlinkToDeath", b"getInterfaceDescriptor", b"decode")), "caller guards")
    print("Verifier DEX matched. 16 classes.")


def replay(frozen, stock, work, donor, prior, deps, catalog, cache, tmp):
    delivery, _ = receiver["prepare"](frozen, stock, prior, catalog, cache, tmp)
    build = tmp / "receiver"
    receiver["make"](frozen, stock, work, donor, delivery, build)
    receiver["inspect"](build)
    compile_client(frozen, work, build, delivery, tmp)
    exercise(frozen, deps, tmp, build, delivery)


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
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
