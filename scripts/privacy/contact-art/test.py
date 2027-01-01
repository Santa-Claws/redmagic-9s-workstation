# SPDX-License-Identifier: Apache-2.0
"""Exercise the disabled one-number route through Android 16 Binder using synthetic data."""
import argparse
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
from runpy import run_path
import stat
import subprocess
import tempfile
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
MERGE = HERE.parents[1] / "play-merge"
ROUTE = MERGE / "contacts-provider"
ART = MERGE / "services-boot-art"
BINDER = ART / "binder"
STOCK = "d473e58f1940687061f438ebcb06295b3ca4b2bba61b0c60ca6b0233a10854d6"


def reviewed(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("review changed " + path.name)
    return path


binder = run_path(str(reviewed(BINDER / "test.py",
    "294a6656e866cdede8bf3f395520fda0a63eecc2151797ee7ce51c7f10c0012d")))
guest = run_path(str(reviewed(ART / "guest/test.py",
    "5554f31cc2d3c753bd84d86e3b95f4788f0f4d9009a09e06f9b2c656bc76d0f5")))
edit, require = binder["edit"], binder["require"]


def array(strings):
    return "{" + ", ".join(json.dumps(s) for s in strings) + "}"


def sql(script):
    # All commands are the pinned contact fixture's fixed, literal statements.
    return array(s.strip() for s in script.split(";") if s.strip())


def sources(frozen, scopes, work):
    reviewed(ROUTE / "route.py", "ae1a1586b89dcc62c236975d8cdf385341af2bda291f98680d1edc5e9fc56952")
    reviewed(ROUTE / "route.java.in", "930dbdb99ee225070445556fa90e5d799b96aabce7227c59e507fb1ab8006cb6")
    host = run_path(str(reviewed(ROUTE / "test.py",
        "b72e29f47dde90909db8b9d50962334abe926b67c19a29c8a0342e657db87627")))
    api = host["api"]
    source = api["inputs"](frozen, scopes)
    transformed = api["transform"](source)
    base = "RedirectedContentProvider.java"
    (work / base).write_text(transformed[base])
    (work / "ContactScope.java").write_bytes(source["ContactScope.java"])
    for name, digest in {
        "ProfileAwareUriMatcher.java": "c330238725b895c606fdee942292f120b98fa568efd498f7f8a17b79f6acda96",
        "ContactLookupKey.java": "f29ebc411bebcdffd287de0917a92dd5551e77f507c06b616f3cdf21c1dd8ba9",
    }.items():
        (work / name).write_bytes(guest["checked"](frozen / api["ROOT"] / name, digest))

    # Lookup-key normalization is an unused dependency of the stock matcher.
    # Preserve the implementation, excluding only two Guava test annotations.
    normalizer = guest["checked"](frozen / api["ROOT"] / "NameNormalizer.java",
            "2befc1a67b6ddb26013c3fcb9d621a5d2985bd663f444a81220faf59449166f8").decode()
    normalizer = edit(normalizer, "import com.google.common.annotations.VisibleForTesting;\n", "")
    require(normalizer.count("@VisibleForTesting") == 2, "changed annotations")
    (work / "NameNormalizer.java").write_text(normalizer.replace("@VisibleForTesting", ""))
    (work / "Hex.java").write_bytes(guest["checked"](frozen / api["ROOT"] / "util/Hex.java",
            "45c46886b7bae0d36da4d183eaef57fd9d71a03bf82fb2bdcccf8821999d8e2b"))

    # Keep the route's query bodies and SQL. Substitute only absent package-state plumbing.
    name = "ScopedContactsProvider.java"
    scoped = transformed[name]
    for unused in ("android.ext.cscopes.ContactScopesApi", "android.ext.cscopes.ContactScopesStorage"):
        scoped = edit(scoped, "import " + unused + ";\n", "")
    for cls in ("GosPackageState", "GosPackageStateFlag"):
        scoped = edit(scoped, "import android.content.pm." + cls + ";",
                      "import com.android.providers.contacts.Fixture." + cls + ";")
    scoped = edit(scoped, "android.app.AppGlobals.", "Fixture.AppGlobals.")
    require(scoped.endswith("\n}\n"), "changed provider")
    (work / name).write_text(scoped[:-2] + (HERE / "arm.java.in").read_text() + "}\n")

    changes = host["CHANGES"]
    stock = source[api["ROOT"] + "ContactsProvider2.java"].decode()
    matcher = 'matcher.addURI(ContactsContract.AUTHORITY, "data/#", DATA_ID);'
    require(stock.count(matcher) == 1 and "public static final int DATA_ID = 3001;" in stock
            and len(changes) == 21, "changed fixture")
    template = (HERE / "Fixture.java.in").read_text()
    for token, value in (
        ("// REGISTER", matcher),
        ("/*BASE*/", sql(host["schema"](source) + host["DATA"])),
        ("/*CHANGES*/", array(changes)),
        ("/*SQL*/", "{" + ", ".join(map(sql, changes.values())) + "}"),
    ):
        template = edit(template, token, value)
    (work / "Fixture.java").write_text(template)
    cases = array(["initial", *changes, "recreated"])[1:-1]
    (work / "Smoke.java").write_text(edit((HERE / "Smoke.java.in").read_text(), "/*CASES*/", cases))


def pack(work):
    # Android uses resources for cursor window defaults and Conscrypt for build properties.
    reviewed(BINDER / "init.c", "86ce5c2c8ffdb6ae43d13dcb393686aec3b37e4e8a7d591b2349469c5ca1fcca")
    binder["pack"](work)
    path = work / "pack.py"
    anchor = "pull('/system/etc/public.libraries.txt')"
    text = edit(path.read_text(), anchor, "pull('/system/framework/framework-res.apk')\n"
                "pull('/system/framework/org.lineageos.platform-res.apk')\n"
                "pull('/apex/com.android.conscrypt/lib64/libjavacrypto.so')\n" + anchor)
    text = edit(text, "'com_android_tethering']", "'com_android_tethering', 'com_android_conscrypt']")
    anchor = "prefix = 'namespace.' + n"
    text = edit(text, anchor, anchor + "\n    if n == 'com_android_conscrypt':\n"
                "        config += f'{prefix}.search.paths = /apex/com.android.conscrypt/lib64\\n'.encode()")
    path.write_text(edit(text, "props = {", "props = {\n        'servicemanager.ready': 'true',"))


def verify(lines, deferred=False):
    markers = ["ART-SMOKE init", "ART-SMOKE exec", "ART-SMOKE exec",
               "CONTACT-ART provider uid=10000 sdk=36",
               "CONTACT-ART reader uid=10001 remote=IContentProvider",
               "CONTACT-ART SQLite rows=23 match=4 stale=19 single-use=23",
               "CONTACT-ART rejected=9",
               "CONTACT-ART revoked fresh=denied held=original requery=original",
               "ART-SMOKE child-ok"]
    if deferred:
        markers[-2:-1] = ["CONTACT-ART revoked fresh=denied held=denied requery=denied",
                          "CONTACT-ART late checks=7", "CONTACT-ART delivered=retained"]
    require([s for s in lines if s.startswith(("ART-SMOKE", "CONTACT-ART"))] == markers,
            "unexpected guest results")
    require(not any(x in line for line in lines for x in
                    ("FATAL EXCEPTION", "Kernel panic", "ART-SMOKE failed")), "guest failure")
    print(*markers, sep="\n")


def run(frozen, out, scopes, work, deferred):
    sources(frozen, scopes, work)
    dex = "4518a994f31b334c936c0a6c4344ae7b0b61a4234fb42c5ab9eae95c17581920"
    if deferred:
        preview = run_path(str(HERE / "deferred.py"))
        preview["patch"](frozen, work, edit, reviewed)
        dex = preview["DEX"]
    framework = reviewed(out / "soong/.intermediates/frameworks/base/framework-minus-apex/android_common/combined/framework.jar",
                         "91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4")
    libcore = reviewed(out / "soong/.intermediates/libcore/core-libart/android_common_apex31/combined/core-libart.jar",
                       "842c273df72a0dd0ee4e79997039175b7ef33c10ec30d91cd9c628a58a46bba0")
    product = out / "target/product/tiro"
    clang = reviewed(frozen / "prebuilts/clang/host/linux-x86/clang-r574158/bin/clang", guest["CLANG"])
    d8 = reviewed(out / "host/linux-x86/framework/d8.jar", guest["D8"])
    sdk = reviewed(frozen / "prebuilts/sdk/36/public/android.jar", guest["SDK"])
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    reviewed(jdk / "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    reviewed(jdk / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    env = dict(PATH=f"{jdk}:/usr/bin:/bin", HOME=str(work), TMPDIR=str(work), LANG="C.UTF-8",
               SCENARIO="binder", APP="1", tp=str(product), cc=str(clang))

    def execute(*cmd, output=subprocess.PIPE):
        return subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL,
                              stdout=output, stderr=subprocess.STDOUT if output != subprocess.PIPE
                              else None, timeout=120, check=True).stdout

    reviewed(BINDER / "ipc.cpp", "e2b5651944fae1fb85847457d55fb84907ca9e9921c6630ccff07258e62397b1")
    binder["native"](execute, frozen, clang, product, work)
    execute("javac", "-J-Xmx448m", "-proc:none", "-source", "17", "-target", "17", "-Xlint:-options",
            "-XDstringConcat=inline", "-cp", f"{framework}:{libcore}", "-sourcepath", "", "-d", "classes",
            *sorted(work.glob("*.java")))
    execute("java", "-Xmx512m", "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
            "--lib", sdk, "--classpath", framework, "--classpath", libcore, "--output", ".", *sorted(work.rglob("*.class")))
    print("Built DEX", sha256((work / "classes.dex").read_bytes()).hexdigest())
    reviewed(work / "classes.dex", dex)
    with ZipFile(work / "fixture.jar", "x") as jar:
        info = ZipInfo("classes.dex")
        info.extra = b"\xfe\xca\x03\x00\x00\x00\x00"
        jar.writestr(info, (work / "classes.dex").read_bytes())
    pack(work)
    inputs = execute("python3", "-IB", "pack.py")
    reviewed(work / "init", "ba2e0b59ce6b70281e338079c457072b23cc34acabbb017a99a11b838102c5ad")
    inventory = b"".join(sorted(inputs.splitlines(keepends=True)))
    require(sha256(inventory).hexdigest() == STOCK, "changed Android dependencies")
    kernel = frozen / "prebuilts/qemu-kernel/arm64/6.12/kernel-6.12-gz"
    (work / "kernel").write_bytes(gzip.decompress(guest["checked"](kernel, guest["KERNEL"])))
    with (work / "console.log").open("xb") as log:
        execute("/usr/bin/qemu-system-aarch64", "-machine", "virt,accel=tcg",
                "-cpu", "max", "-smp", "2", "-m", "4096M", "-kernel", "kernel",
                "-initrd", "ramfs", "-append", "console=ttyAMA0 panic=1 quiet",
                "-nodefaults", "-no-user-config", "-nic", "none", "-display", "none",
                "-serial", "stdio", "-monitor", "none", "-no-reboot", output=log)
    lines = (work / "console.log").read_text(errors="replace").splitlines()
    try:
        verify(lines, deferred)
    except ValueError:
        for line in lines:
            if line.startswith(("CONTACT-ART ", "ART-SMOKE", "java.", "android.", "\tat ")):
                print(line[:150])
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("frozen", "out", "scopes", "scratch"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--deferred", action="store_true", help="compare the guarded remote window")
    args = parser.parse_args()
    os.umask(0o077)
    s = args.scratch.lstat()
    if (not os.getuid() or not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid()
            or stat.S_IMODE(s.st_mode) != 0o700):
        parser.error("run unprivileged in own private scratch (0700)")
    scratch = args.scratch.resolve()
    paths = [p.resolve() for p in (args.frozen, args.out, args.scopes)]
    if any(scratch.is_relative_to(path) for path in [*paths, HERE.parents[2]]):
        parser.error("scratch must be outside inputs and public repo")
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        run(*paths, Path(temp), args.deferred)
