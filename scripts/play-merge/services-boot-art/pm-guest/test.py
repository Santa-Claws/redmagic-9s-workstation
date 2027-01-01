# SPDX-License-Identifier: Apache-2.0
"""Run an offline Android 16 package scan in volatile QEMU memory."""

from hashlib import sha256
import gzip
import os
from pathlib import Path
from runpy import run_path
import stat
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GUEST = HERE.parent / "guest"
BINDER = HERE.parent / "binder"
DEX = "30d4000cd1f846fe6c703f7c3d691301a30aa4db5cc0de7fb92cabdece2f8e06"
STOCK = "2fb4e04742fab9827c38024e4863081f92c28d41c88dabcba577d4ac6177ecf4"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(path, digest):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, f"review changed {path.name}")
    return path


def cluster(frozen, out, catalog):
    plan = run_path(str(pin(ROOT / "sdk-split-plan/test.py",
        "f8a8fc6c9798b47405edace7948b8a913d527a7d25877b67516b370abbbbe459")))
    verifier = run_path(str(plan["verify_tools"](frozen, out / "host/linux-x86/bin")))
    index = verifier["index"]
    data = pin(catalog / "metadata.1.0.sjson", index["FIRST_SHA256"]).read_bytes()
    name, version = "com.google.android.gms", 264032035
    package = index["verified"]((catalog / "build.gradle.kts").read_bytes(), data, index["FIRST_TIME"])[name]
    require(index["candidate"](package, 1011) == version
            and verifier["EXPECTED"][name][1][-1] in package["signatures"], "wrong generation")
    variant = package["variants"][str(version)]
    require(variant["staticDeps"] == ["app.grapheneos.gmscompat >= 1011"], "changed dependency")
    parts = {"base.apk" if key == "base" else f"split_{key}.apk"
             for key in plan["expected"](name, companion=1011)}
    files = {f: (size, digest) for f, size, digest in zip(
        variant["apks"], variant["apkSizes"], variant["apkHashes"], strict=True) if f in parts}
    path = catalog / name / str(version)
    require(len(parts) == 12 and set(files) == parts == {p.name for p in path.iterdir()},
            "unexpected file set")
    for f, (size, digest) in files.items():
        st = (path / f).lstat()
        require(stat.S_ISREG(st.st_mode) and st.st_size == size and 0 < size <= 256 * 1024**2,
                "invalid package file")
    return files


def pack(binder, work, files):
    binder["pack"](work)
    edit = binder["edit"]
    script = work / "pack.py"
    text = edit(script.read_text(), "bcp.append('/system/framework/fixture.jar')",
                "bcp += ['/system/framework/services.jar', '/system/framework/fixture.jar']")
    resources = """pull('/system/framework/framework-res.apk')
pull('/system/framework/org.lineageos.platform-res.apk')
cluster = P(os.environ['CATALOG']) / 'com.google.android.gms/264032035'
for name, (size, digest) in FILES.items():
    raw = (cluster / name).read_bytes()
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('changed package data')
    add('/candidate/com.google.android.gms/' + name, raw, 0o100444)
"""
    anchor = "pull('/system/etc/public.libraries.txt')"
    text = edit(text, anchor, resources.replace("FILES", repr(files)) + anchor)
    anchor = "lib('libframework-connectivity-jni.so')"
    text = edit(text, anchor, anchor + "\nlib('libvintf_jni.so')\n"
                "pull('/apex/com.android.conscrypt/lib64/libjavacrypto.so')")
    text = edit(text, "'com_android_tethering']", "'com_android_tethering', 'com_android_conscrypt']")
    anchor = "prefix = 'namespace.' + n"
    text = edit(text, anchor, anchor + "\n    if n == 'com_android_conscrypt':\n"
                "        config += f'{prefix}.search.paths = /apex/com.android.conscrypt/lib64\\n'.encode()")
    script.write_text(edit(text, "props = {", "props = {\n        'servicemanager.ready': 'true',"))


def verify(lines):
    markers = ["ART-SMOKE init", "ART-SMOKE exec", "ART-SMOKE exec", "PM START",
               "PM LITE", "PM PARSED", "PM SIGNED", "PM POLICY", "PM SINGLETON OK",
               "PM PARCEL OK", "ART-SMOKE child-ok"]
    require([line for line in lines if line.startswith(("ART-SMOKE", "PM "))] == markers,
            "guest trace mismatch")
    require([line for line in lines if line.startswith("EMPTY ")] ==
            ["EMPTY READY", "EMPTY NULL", "EMPTY NULL"], "unexpected Binder context")
    for fallback in ("SystemConfig is being accessed by a process other than system_server",
                     "Failed to get a response from PLATFORM_COMPAT_SERVICE"):
        require(any(fallback in line for line in lines), "review changed fallback")
    require(not any(bad in line for line in lines for bad in
                    ("FATAL EXCEPTION", "Kernel panic", "ART-SMOKE failed")), "guest failure")
    print(*markers, sep="\n")


def stage(frozen, out, catalog, work, *, source=HERE / "Cluster.java", extra=(),
          dex=DEX, dependencies=()):
    """A trial may compile additional Java inputs with its own mandatory DEX pin."""
    require(not (source != HERE / "Cluster.java" or extra or dependencies) or dex != DEX,
            "modified scan requires a separate digest")
    files = cluster(frozen, out, catalog)
    binder = run_path(str(pin(BINDER / "test.py",
            "294a6656e866cdede8bf3f395520fda0a63eecc2151797ee7ce51c7f10c0012d")))
    pin(BINDER / "init.c", "86ce5c2c8ffdb6ae43d13dcb393686aec3b37e4e8a7d591b2349469c5ca1fcca")
    pin(BINDER / "ipc.cpp", "e2b5651944fae1fb85847457d55fb84907ca9e9921c6630ccff07258e62397b1")
    services = pin(out / "soong/.intermediates/frameworks/base/services/services/android_common/combined/services.jar",
                   "21c6737d4517531b24741b5a2d8a8ea93ba632502537830cc6f3dbbc23fd5b6f")
    guest = run_path(str(pin(GUEST / "test.py",
            "5554f31cc2d3c753bd84d86e3b95f4788f0f4d9009a09e06f9b2c656bc76d0f5")))
    framework = pin(out / "soong/.intermediates/frameworks/base/framework-minus-apex/android_common/combined/framework.jar",
                    "91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4")
    read = guest["checked"]
    product = out / "target/product/tiro"
    clang = pin(frozen / "prebuilts/clang/host/linux-x86/clang-r574158/bin/clang", guest["CLANG"])
    d8 = pin(out / "host/linux-x86/framework/d8.jar", guest["D8"])
    sdk = pin(frozen / "prebuilts/sdk/36/public/android.jar", guest["SDK"])
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    pin(jdk / "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    pin(jdk / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    env = dict(PATH=f"{jdk}:/usr/bin:/bin", HOME=str(work), TMPDIR=str(work), LANG="C.UTF-8",
               SCENARIO="pm", CATALOG=str(catalog), APP="1", tp=str(product), cc=str(clang))

    def execute(*cmd, output=subprocess.PIPE):
        return subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL,
                              stdout=output, stderr=subprocess.STDOUT if output != subprocess.PIPE
                              else None, timeout=180, check=True).stdout

    binder["native"](execute, frozen, clang, product, work)
    cp = os.pathsep.join(map(str, (framework, services, *dependencies)))
    execute("javac", "-J-Xmx448m", "-proc:none", "-source", "17", "-target", "17", "-Xlint:-options",
            "-XDstringConcat=inline", "-cp", cp, "-sourcepath", "", "-d", "classes",
            source, HERE / "Smoke.java", HERE / "Empty.java", *extra)
    classes = sorted((work / "classes").rglob("*.class"))
    execute("java", "-Xmx512m", "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
            "--lib", sdk, "--classpath", framework, "--classpath", services, "--output", ".", *classes)
    with ZipFile(work / "fixture.jar", "x") as jar:
        info = ZipInfo("classes.dex")
        info.extra = b"\xfe\xca\x03\x00\x00\x00\x00"  # align DEX start at 48
        jar.writestr(info, read(work / "classes.dex", dex))
    pack(binder, work, files)
    inputs = execute("python3", "-IB", "pack.py")
    pin(work / "init", "0c4713b21e69c0a9c3fb9f666c429ff3f11311110aa46c53ee4e7f6ae67445df")
    inventory = b"".join(sorted(inputs.splitlines(keepends=True)))
    require(sha256(inventory).hexdigest() == STOCK, "changed stock dependencies")
    (work / "inventory").write_bytes(inventory)
    kernel = frozen / "prebuilts/qemu-kernel/arm64/6.12/kernel-6.12-gz"
    (work / "kernel").write_bytes(gzip.decompress(read(kernel, guest["KERNEL"])))
    return execute


def boot(execute, work):
    with (work / "console.log").open("xb") as log:
        execute("/usr/bin/qemu-system-aarch64", "-machine", "virt,accel=tcg",
                "-cpu", "max", "-smp", "2", "-m", "4096M", "-kernel", "kernel",
                "-initrd", "ramfs", "-append", "console=ttyAMA0 panic=1 quiet",
                "-nodefaults", "-no-user-config", "-nic", "none", "-display", "none",
                "-serial", "stdio", "-monitor", "none", "-no-reboot", output=log)
    verify((work / "console.log").read_text(errors="replace").splitlines())


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("test.py FROZEN STOCK_OUT CATALOG PRIVATE_SCRATCH")
    os.umask(0o077)
    s = Path(sys.argv[-1]).lstat()
    require(os.getuid() and stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid()
            and stat.S_IMODE(s.st_mode) == 0o700, "run unprivileged in own private scratch (0700)")
    frozen, out, catalog, scratch = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    for path in (frozen, out, catalog, ROOT.parents[1]):
        require(not scratch.is_relative_to(path), "separate scratch required")
    work = Path(tempfile.mkdtemp(dir=scratch, prefix="pm."))
    print("Private run", work.name, flush=True)
    try:
        boot(stage(frozen, out, catalog, work), work)
    finally:
        for name in ("ramfs", "kernel"):
            (work / name).unlink(missing_ok=True)
