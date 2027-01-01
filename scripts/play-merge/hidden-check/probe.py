"""Recreate evidence in disposable scratch from a trusted host compile workspace."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit import check, baseline, compare, digest, inventory, library, regular

CP = {
    "frameworks/base/framework-minus-apex/android_common/combined/framework.jar":
        "91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4",
    "frameworks/base/framework/android_common/turbine-combined/framework.jar":
        "85616c4dfa395a52199a7353a2f5f6e7a7111eee5d7643de0cd210ed5845cc28",
    "external/conscrypt/conscrypt/android_common_apex31/combined/conscrypt.jar":
        "5ec956bce0e88a42a6eb0b7939f3c850c4b9074b5470227488bc44c2cab0a0e0",
}


def pinned(root, name, pin):
    p = regular(root, name)
    check(digest(p) == pin, "input changed " + name)
    return p


def check_generated(root, revision):
    # Ignore only the tool invocation written into the generated block comment.
    # Android's AIDL generator records absolute paths and temporary output names.
    names = sorted(str(p.relative_to(root)) for p in root.rglob("*.java")
                   if revision in (6, 7) or p.name not in {"IPackageInstaller.java", "IPermissionManager.java", "IUsbManager.java"})
    h, invocations = sha256(), 0
    for name in names:
        raw = regular(root, name).read_bytes()
        lines = raw.splitlines(keepends=True)
        if len(lines) > 3 and lines[2].startswith(b" * Using: "):
            check(b"*/" not in lines[2] and b"\\" not in lines[2] and lines[2].isascii(),
                  "unsafe generated AIDL comment")
            invocations += 1
            lines[2] = b" * Using: (host invocation)\n"
            raw = b"".join(lines)
        h.update(name.encode() + b"\x00" + sha256(raw).digest())
    expected = ("114346ede6ca0f022931a5e709abf342004801ba911f5f08e6e3fb3b838bb4c5" if revision == 7 else
                "5d9ee8f3cd39ff71e12936ddeeea1728aaf6e4dbf2968005d9654095b60e4fb3" if revision == 6 else
                "01f1d464ea4842eceef49be7b866a7ef9be55f2cb801b0fcf85e7ca3e53fc499")
    check(invocations == 8 and h.hexdigest() == expected, "generated source inputs changed")
    return names


def run_probe(frozen, out, preview, host, lib, work):
    pins = inventory(frozen, preview)
    boot, lists = baseline(out, frozen)
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    java = pinned(jdk, "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    javac = pinned(jdk, "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    tools = out / "host/linux-x86/framework"
    c2 = pinned(tools, "class2nonsdklist.jar", "ddc655d44dfedd51f940d5d9ca6fa4bec11f99107cf59a504de3c733b96a7bbd")
    d8 = pinned(tools, "d8.jar", "a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc")
    base = out / "soong/.intermediates"
    system = base / "libcore/core-all-system-modules/android_common/system"
    pinned(system, "lib/modules", "e887a8f9a749744c35d1db23b8f06f73071a40da4550a48e1c4af7894bbbd81b")
    cp = [pinned(base, path, pin) for path, pin in CP.items()]
    cp.append(pinned(frozen, "prebuilts/sdk/current/androidx/m2repository/androidx/annotation/"
                     "annotation-jvm/1.11.0-alpha01/annotation-jvm-1.11.0-alpha01.jar",
                     "0ede7cf06eb15210786f0dedd2a436906ec70f320749ccc12ffdbdfd342852b8"))
    ann = "android/annotation/SuppressLint.class"
    lint = pinned(host, "base/" + ann, "7b295101f7eab24efd47816ff95da3ebd9da9694114dd2c6b7d0df01fe7a3cce")
    (work / "patch" / ann).parent.mkdir(parents=True)
    (work / "patch" / ann).write_bytes(lint.read_bytes())
    gen = host / "gen"
    generated = check_generated(gen, pins[0])
    tree = preview / "tree"
    framework = tree / "frameworks/base"
    sources = [p for group in ("core", "location")
               for p in sorted((framework / group / "java").rglob("*.java"))]
    src = tree / "packages/apps/GmsCompat/lib/src"
    if pins[0] == 7:
        check(lib is None and not src.parent.exists(), "standalone profile must omit the library")
    else:
        check(lib is not None, "required library input missing")
    for path in src.rglob("*"):
        if path.is_file():
            check(regular(lib / "src", str(path.relative_to(src))).read_bytes() == path.read_bytes(),
                  "library source mismatch")
    env = {"PATH": "/usr/bin:/bin", "TMPDIR": str(work), "LC_ALL": "C.UTF-8"}
    opts = dict(cwd=work, env=env, check=True)
    run([javac, "-J-Xmx768m", "-J-XX:-UsePerfData", "-XDstringConcat=inline", "-proc:none",
         "-source", "17", "-target", "17", "--system", system, "-cp", ":".join(map(str, cp)),
         "--patch-module", "java.base=patch", "-d", "classes", *sources,
         *(gen / name for name in generated)], **opts)
    with ZipFile(work / "probe.jar", "w") as jar:
        for p in (work / "classes").rglob("*.class"):
            jar.write(p, str(p.relative_to(work / "classes")))
    vm = [java, "-Xmx512m", "-XX:-UsePerfData", "-Djava.io.tmpdir=" + str(work)]
    run([*vm, "-jar", c2, "-s", out / "soong/hiddenapi/hiddenapi-stub-flags.txt",
         "-w", "flags.csv", "probe.jar"], **opts)
    with (work / "members.txt").open("wb") as members:
        run([*vm, "-jar", c2, "-m", "probe.jar"], stdout=members, **opts)
    data = compare(work, pins, out, frozen, lists)
    if pins[0] == 7:
        print("Standalone framework checked. No library present or runtime validation.")
        return
    run([*vm, "-cp", d8, "com.android.tools.r8.D8", "--min-api", "36", "--output", "compat.zip",
         regular(lib, "relocated.jar")], **opts)
    library(frozen, out, boot, work / "compat.zip", data, pins[0])
    print("Host-only probe complete. No candidate graph or runtime validation.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for key in ("frozen", "stock", "preview", "host"):
        parser.add_argument(key, type=Path)
    parser.add_argument("library", type=Path, nargs="?")
    paths = [p.resolve(strict=True) if p else None for p in vars(parser.parse_args()).values()]
    check(all(":" not in str(p) for p in paths), "classpath separator in input")
    with TemporaryDirectory(prefix="tiro-hidden-") as tmp:
        run_probe(*paths, Path(tmp).resolve())
