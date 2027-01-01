"""Build both sides of a separate v179 IPC contract, without patching an Android checkout."""
from argparse import ArgumentParser
import os
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dictionary
from dictionary import check, replace, foundation, DESCRIPTOR, PKG
from policy import CHANGED, DESCRIPTOR as V1
from wire import G, LOCAL, OLD, NAMES, compare
from verify import without_names

CONTRACTS = "a026379c463f014d372af32738ae1d176a3edce94a340fcec8d2e1ffdde88b10"


def relocate(src, name, before, after):
    if name not in CHANGED:
        check("StartupV" not in src, "unexpected startup descriptor")
        return src
    check(src.count("StartupV") == 1, "ambiguous startup descriptor")
    return replace(src, OLD + "." + name + before + '"', OLD + "." + name + after + '"')


def body(source):
    head, marker, text = source.partition("*/\n")
    check(head.startswith("/*\n * This file is auto-generated.") and marker, "unexpected header")
    return text


def check_contract(base, generated, api, app):
    total = denied = 0
    for name in NAMES:
        original = (base / "gen" / G / (name + ".java")).read_text()
        platform = (generated / G / (name + ".java")).read_text()
        check(body(platform) == body(relocate(original, name, V1, DESCRIPTOR)), "platform changed")
        public = (api / G / (name + ".java")).read_text()
        check(body(public) == body(without_names(platform)), "SDK caller drift")
        local = (app / LOCAL / (name + ".java")).read_text()
        total += compare(relocate(public, name, DESCRIPTOR, ""), relocate(local, name, DESCRIPTOR, ""), name)
        if name in CHANGED:
            for other in (V1, ".CapsV1", ".StartupV2_" + "0" * 64, ""):
                bad = relocate(local, name, DESCRIPTOR, other)
                try:
                    relocate(bad, name, DESCRIPTOR, "")
                except ValueError:
                    denied += 1
                else:
                    raise AssertionError("mixed contract")
    check(total == 32 and denied == 8, "contract count")
    print("v179 platform, public caller and SDK companion matched 32 transactions. 8 mixed contracts refused.")


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        f.write(text)
    return path


def prepare(frozen, stock, joint, root):
    old = root / "previous"
    old.mkdir()
    foundation["build"](frozen, stock, joint, old)
    original = joint / "work/contracts"
    foundation["inventory"](original, 5, CONTRACTS)
    platform = stock / "host/linux-x86/bin/aidl"
    prep = stock / "soong/framework.aidl"
    private = root / "src"
    local = root / "contracts"
    for src, dst, pkg in ((old / "src", private, G), (original, local, LOCAL)):
        for name in NAMES:
            rel = Path(pkg) / (name + ".aidl")
            write(dst / rel, relocate((src / rel).read_text(), name, V1, DESCRIPTOR))
    env = dict(PATH="/usr/bin:/bin", TMPDIR=str(root), HOME=str(root), LC_ALL="C.UTF-8")
    opts = dict(cwd=root, env=env, check=True, timeout=90)
    gen, api, app = (root / n for n in ("gen", "caller", "app"))
    include = ["-I" + str(frozen / foundation["CORE"]),
               "-I" + str(frozen / "frameworks/native/libs/permission/aidl")]
    for folder, output, pkg in ((private, gen, G), (private, api, G), (local, app, LOCAL)):
        params = (["--transaction_names", "--min_sdk_version=current", *include]
                  if output == gen else ["--min_sdk_version=36"])
        run([platform, "--lang=java", *params, "-p" + str(prep), "-I" + str(folder), "-o" + str(output),
             *(folder / pkg / (name + ".aidl") for name in NAMES)], **opts)
        check({p for p in output.rglob("*") if p.is_file()} ==
              {output / pkg / (name + ".java") for name in NAMES}, "unexpected generated files")
    check_contract(old, gen, api, app)
    return gen, api, app


def compile_both(frozen, stock, root, caps, data):
    pre = frozen / "prebuilts"
    j = pre / "jdk/jdk21/linux-x86/bin"
    sdk = pre / "sdk/36/public/android.jar"
    base = stock / "soong/.intermediates"
    system = base / "libcore/core-all-system-modules/android_common/system"
    jar = base / "frameworks/base/framework-minus-apex/android_common/combined/framework.jar"
    env = dict(PATH="/usr/bin:/bin", TMPDIR=str(root), HOME=str(root), LC_ALL="C.UTF-8")
    opts = dict(cwd=root, env=env, check=True, timeout=90)
    cc = [j / "javac", "-J-Xmx384m", "-J-XX:ActiveProcessorCount=2", "-proc:none", "-sourcepath", ""]
    decoder = write(root / "inputs/Caps.java", "package " + OLD + ";\n" + caps)
    encoder = write(root / "inputs/Snapshot.java", "package " + PKG + ";\n" + dictionary.snapshot())
    run([*cc, "--system", system, "-XDstringConcat=inline", "-source", "17", "-target", "17",
         "-classpath", jar, "-d", "platform-classes", decoder, *sorted((root / "gen").rglob("*.java"))], **opts)
    for side, extra in (("caller", [decoder]), ("app", [encoder, data / "GmsCompatConfigParser.java",
                                                       data / "PinnedHolder.java"])):
        run([*cc, "--release", "17", "-cp", sdk, "-d", side + "-classes",
             *extra, *sorted((root / side).rglob("*.java"))], **opts)
    for side, count in (("platform", 22), ("caller", 22), ("app", 28)):
        files = list((root / (side + "-classes")).rglob("*.class"))
        check(len(files) == count, f"unexpected {side} class count {len(files)}")
        for path in files:
            raw = path.read_bytes()
            check(V1.encode() not in raw, "old descriptor in " + path.name)
            if path.stem in CHANGED:
                check(DESCRIPTOR.encode() in raw, "missing v179 descriptor")
    print("v179 encoder and decoder built against SDK 36. Platform files compiled with stock framework.")


def build(frozen, stock, joint, host, catalog, cache, root):
    prepare(frozen, stock, joint, root)
    data = root / "delivery"
    data.mkdir()
    caps = dictionary.build(frozen, stock, host, catalog, cache, data)
    compile_both(frozen, stock, root, caps, data)


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "joint", "host", "catalog", "cache", "scratch"):
        cli.add_argument(name, type=Path)
    *inputs, scratch = [p.resolve(strict=True) for p in vars(cli.parse_args()).values()]
    if (scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077
            or any(scratch.is_relative_to(p) for p in [*inputs, HERE.parents[2]])):
        cli.error("use private external scratch")
    with TemporaryDirectory(dir=scratch) as root:
        build(*inputs, Path(root))


if __name__ == "__main__":
    main()
