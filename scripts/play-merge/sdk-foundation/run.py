"""Extract the five platform interfaces from a verified joint run. No Android tree writes."""
from argparse import ArgumentParser
from hashlib import file_digest, sha256
import os
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sdk-joint"))
from overlay import check, verify, FINAL, G
from verify import NAMES, contract
from wire import LOCAL

CORE = "frameworks/base/core/java"
INTERFACES = "9578b812135ef25ec2323888bcf2c6ad1a756000ba15d69100f3b01da6e4561a"
TWINS = "c06af356d409f11d7a33e1705a7032f4ac7235083e573662ac42cf19f77aead4"
CLASSES = "275437def0317652d454e0c3c60e8403705d89b700b8aff80cc959b700c20f7a"


def require(path, expected):
    with path.open("rb") as f:
        check(file_digest(f, "sha256").hexdigest() == expected, "review changed " + path.name)
    return path


def inventory(root, count, expected):
    check(root.is_dir() and root.resolve() == root, "invalid input directory")
    found = []
    digest = sha256()
    for file in sorted(root.rglob("*")):
        check(not file.is_symlink(), "refusing symlink")
        if file.is_dir():
            continue
        check(file.is_file(), "unexpected special file")
        name = file.relative_to(root)
        found.append(name)
        digest.update(str(name).encode() + b"\0" + sha256(file.read_bytes()).digest())
    check(len(found) == count and digest.hexdigest() == expected, "unexpected " + root.name)
    return found


def build(frozen, stock, joint, root):
    orig = joint / "build"
    work = joint / "work"
    verify(orig / "tree", 169, FINAL)
    inventory(work / "startup-app" / LOCAL, 5, TWINS)
    base = stock / "soong/.intermediates"
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86"
    javac = require(jdk / "bin/javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    require(jdk / "lib/modules", "4bddbec43a2fbf497528b9b0227a285e80c015c825921dc7a4181bdb4176ad36")
    aidl = require(stock / "host/linux-x86/bin/aidl", "2f7c4260143406ab7feb9cf7e27fd6746f512b71250d30e76d271a9f0dcf6324")
    prep = require(stock / "soong/framework.aidl", "f23af11abf91115aaa4de52b43248989aab7e730af25337c1784edd53157c825")
    jar = require(base / "frameworks/base/framework-minus-apex/android_common/combined/framework.jar",
                  "91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4")
    system = base / "libcore/core-all-system-modules/android_common/system"
    require(system / "lib/modules", "e887a8f9a749744c35d1db23b8f06f73071a40da4550a48e1c4af7894bbbd81b")
    require(system / "lib/jrt-fs.jar", "a4be90296718af401080e1a2d83d786b144e170d8d8428be70d3ebf0bbe3c7e3")

    src = root / "src"
    files = [Path(G) / (name + ".aidl") for name in NAMES]
    for rel in files:
        target = src / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((orig / "tree" / CORE / rel).read_bytes())
    inventory(src, 5, INTERFACES)
    # Avoid stock app and server overlays. This classpath contains no companion or joint output.
    env = dict(HOME=str(root), TMPDIR=str(root), PATH="/usr/bin:/bin", LC_ALL="C.UTF-8")
    run([aidl, "--lang=java", "--transaction_names", "--min_sdk_version=current", "-I" + str(src),
         "-I" + str(frozen / CORE), "-I" + str(frozen / "frameworks/native/libs/permission/aidl"),
         "-p" + str(prep), "-o" + str(root / "gen"), *(src / f for f in files)], cwd=src, env=env, check=True)
    generated = [root / "gen" / f.with_suffix(".java") for f in files]
    check(set(generated) == {p for p in (root / "gen").rglob("*") if p.is_file()}, "unexpected Java")
    contract(work, root)
    classes = root / "classes"
    run([javac, "-J-Xmx256m", "-J-XX:ActiveProcessorCount=2", "--system", system, "-proc:none",
         "-XDstringConcat=inline", "-source", "17", "-target", "17", "-sourcepath", "",
         "-classpath", jar, "-d", classes, *generated], cwd=root, env=env, check=True)
    for name in inventory(classes, 20, CLASSES):
        check((classes / name).read_bytes() == (orig / "classes" / name).read_bytes(),
              "class differs from joint build")
    print("PASS 5 platform sources, 20 byte-identical classes. No stock source replacements.")


def main():
    os.umask(0o077)
    ap = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "joint"):
        ap.add_argument(name, type=Path)
    ap.add_argument("--out", type=Path, help="new directory under private scratch")
    opts = ap.parse_args()
    inputs = tuple(p.resolve(strict=True) for p in (opts.frozen, opts.stock, opts.joint))
    if opts.out is None:
        with TemporaryDirectory() as scratch:
            build(*inputs, Path(scratch).resolve())
        return
    parent = opts.out.parent.resolve(strict=True)
    check(not parent.stat().st_mode & 0o077 and opts.out.name not in ("", ".", ".."),
          "use new output with private parent")
    check(not any(parent.is_relative_to(p) for p in (*inputs, HERE.parents[2])), "output inside inputs")
    root = parent / opts.out.name
    root.mkdir(mode=0o700)
    build(*inputs, root)


if __name__ == "__main__":
    main()
