# SPDX-License-Identifier: Apache-2.0
"""Run a fixed cross-process ARM64 Binder regression in volatile QEMU memory."""

from hashlib import sha256
import gzip
import os
from pathlib import Path
from runpy import run_path
import shutil
import stat
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GUEST = HERE.parent / "guest"
RECEIPT = ROOT / "services-early/receipt"
NATIVE = "9ac2109da3941d0d5889fb19f11359078deaac381e7b87cd98fd52db1f3c1f09"
DEX = "00ec090b97c59a1a22789efb94398054e68ad5aa37ae8cdd512fb198af0031ab"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(path, digest):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, f"review changed {path.name}")
    return path


def edit(text, old, new):
    require(text.count(old) == 1, "review fixture integration")
    return text.replace(old, new)


def probe(work):
    original = pin(RECEIPT / "guest/StartupProbe.java",
                   "b67105be563943e4423c5ece8f1dc9fbb67f221ad53064d230794598e17a0f5e")
    text = original.read_text()
    for old, new in (
        ("private static ApplicationInfo app(", "static ApplicationInfo app("),
        ("private static Bundle reply(", "static Bundle reply("),
        ("transport(app(uid, mode != 0), mode)", "(ApplicationInfo) ProbeWire.read(mode, 0)"),
        ("reply(mode == 4 ? uid + 1 : uid, 30, mode, false)", "(Bundle) ProbeWire.read(mode, 1)"),
        ("reply(uid, mode == 10 ? 32 : 30, mode, true)", "(Bundle) ProbeWire.read(mode, 2)"),
        ("uid == 10000", "uid == 10001"),
    ):
        text = edit(text, old, new)
    target = work / "StartupProbe.java"
    target.write_text(text)
    return target


def sources(work, delivery):
    identity = run_path(str(pin(ROOT / "services-identity/prepare.py",
        "7639760bce486e7eeff6980e5d18b17f9f18c16c7d76fd1bffd9b471d860bc0c")))
    policy = run_path(str(pin(RECEIPT / "policy.py",
        "2a49dfe4297b624ed2f2ee4838e1b0f00aae22fe09d3adc43a52dab118f8eb15")))
    bound = ROOT / "sdk-bound-state"
    source = pin(bound / "OwnerSnapshot.java", "d2797ec749f23925e74ba04a645bc152d1c885ed7df7154bd1a9ca8e8411a4e2")
    return [
        identity["specialize"](source, work / "identity" / source.name, require),
        pin(bound / "OwnerBind.java", "bcddec7196ced35d677f8881fa9425c769db3949e266fe2ee71d549612e5f724"),
        pin(RECEIPT.parent / "EarlyLaunch.java", "882e44f0da5a03d83fcbcebe058ad96a23a0d9df22240062917e3cecbd663a58"),
        pin(RECEIPT / "OwnerObservation.java", "674761350d532b14ac3e230c979f5ca716618e94b688f18cbf487f011ebed37d"),
        pin(RECEIPT / "PreparedLaunch.java", "62e811866844ab7c8d223b877264c94c1cdb167335b3756d3e1abe7b32198155"),
        pin(policy["model"](delivery, work), "6f23f14fb4e79710063a0f3c6a7e25e0488186ed2f30cbb8b431d9e339a85965"),
        work / "Caps.java",
        probe(work), HERE / "ProbeWire.java", HERE / "Smoke.java",
    ]


def native(run, frozen, clang, product, work):
    headers = """
        bionic/libc/include bionic/libc/kernel/uapi/asm-arm64 bionic/libc/kernel/uapi
        bionic/libc/kernel/android/uapi bionic/libc/kernel/android/scsi bionic/libc/platform
        frameworks/native/libs/binder/include frameworks/native/libs/binder/ndk/include_cpp
        frameworks/base/core/jni system/core/libutils/include system/core/libutils/binder/include
        system/core/libcutils/include system/logging/liblog/include libnativehelper/include_jni
        system/libbase/include
    """.split()
    includes = [arg for path in headers for arg in ("-isystem", frozen / path)]
    run(clang, f"--sysroot={frozen}/bionic", "--target=aarch64-linux-android36", "-std=gnu++20",
        "-fno-exceptions", "-fno-rtti", "-fPIC", "-shared", "-nostdlib", "-fuse-ld=lld",
        "-Wl,--no-undefined", "-Wl,-soname,libfixture.so", "-Wl,-z,max-page-size=16384",
        "-nostdinc++", "-isystem", clang.parent.parent / "include/c++/v1", *includes,
        HERE / "ipc.cpp", f"-L{product}/system/lib64", f"-L{product}/apex/com.android.runtime/lib64/bionic",
        "-landroid_runtime", "-lbinder", "-lutils", "-lc++", "-lc", "-o", "libfixture.so")
    pin(work / "libfixture.so", NATIVE)


def pack(work):
    text = pin(GUEST / "pack.py",
               "fa8623acfa09376c7d9911fd05b37006417a71cee170662d0bbe2cc4ab25abfc").read_text()
    text = edit(text, "app = os.environ", "bcp.append('/system/framework/fixture.jar')\napp = os.environ")
    text = edit(text, "add('/classes.dex', P('classes.dex').read_bytes(), 0o100444)",
                "add('/system/framework/fixture.jar', P('fixture.jar').read_bytes(), 0o100444)\n"
                "add('/system/lib64/libfixture.so', P('libfixture.so').read_bytes(), 0o100555)")
    (work / "pack.py").write_text(text)
    shutil.copyfile(HERE / "init.c", work / "init.c")


def verify(lines):
    markers = ["ART-SMOKE init", "ART-SMOKE exec", "ART-SMOKE exec", "GUEST READY",
               "GUEST REJECT OK", "GUEST CALLBACK uid10000", "GUEST SERVER uid10001",
               "TIRO_STARTUP_OK cases=16", "GUEST OBSERVATION OK requests=45",
               "GUEST DEATH OK", "GUEST IPC OK", "ART-SMOKE child-ok"]
    require([line for line in lines if line.startswith(("ART-SMOKE", "GUEST", "TIRO_"))] == markers,
            "guest trace mismatch")
    require(not any(bad in line for line in lines for bad in
                    ("FATAL EXCEPTION", "Kernel panic", "ART-SMOKE failed")), "guest failure")
    print(*markers, sep="\n")


def run(frozen, out, delivery, work):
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
               SCENARIO="binder", APP="1", tp=str(product), cc=str(clang))

    def execute(*cmd, output=subprocess.PIPE):
        return subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL,
                              stdout=output, stderr=subprocess.STDOUT if output != subprocess.PIPE
                              else None, timeout=110, check=True).stdout

    native(execute, frozen, clang, product, work)
    execute("javac", "-J-Xmx448m", "-proc:none", "-source", "17", "-target", "17", "-Xlint:-options",
            "-XDstringConcat=inline", "-cp", framework, "-sourcepath", "", "-d", "classes",
            *sources(work, delivery))
    classes = sorted((work / "classes").rglob("*.class"))
    execute("java", "-Xmx512m", "-cp", d8, "com.android.tools.r8.D8", "--release", "--min-api", "36",
            "--lib", sdk, "--classpath", framework, "--output", ".", *classes)
    with ZipFile(work / "fixture.jar", "x") as jar:
        info = ZipInfo("classes.dex")
        info.extra = b"\xfe\xca\x03\x00\x00\x00\x00"  # align DEX start at 48
        jar.writestr(info, read(work / "classes.dex", DEX))
    pack(work)
    inputs = execute("python3", "-IB", "pack.py")
    pin(work / "init", "ba2e0b59ce6b70281e338079c457072b23cc34acabbb017a99a11b838102c5ad")
    inventory = b"".join(sorted(inputs.splitlines(keepends=True)))
    require(sha256(inventory).hexdigest() == guest["STOCK"], "changed stock dependencies")
    (work / "inventory").write_bytes(inventory)
    kernel = frozen / "prebuilts/qemu-kernel/arm64/6.12/kernel-6.12-gz"
    (work / "kernel").write_bytes(gzip.decompress(read(kernel, guest["KERNEL"])))
    with (work / "console.log").open("xb") as log:
        execute("/usr/bin/qemu-system-aarch64", "-machine", "virt,accel=tcg",
                "-cpu", "max", "-smp", "2", "-m", "4096M", "-kernel", "kernel",
                "-initrd", "ramfs", "-append", "console=ttyAMA0 panic=1 quiet",
                "-nodefaults", "-no-user-config", "-nic", "none", "-display", "none",
                "-serial", "stdio", "-monitor", "none", "-no-reboot", output=log)
    verify((work / "console.log").read_text(errors="replace").splitlines())


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("test.py FROZEN STOCK_OUT DELIVERY PRIVATE_SCRATCH")
    os.umask(0o077)
    s = Path(sys.argv[-1]).lstat()
    require(os.getuid() and stat.S_ISDIR(s.st_mode) and s.st_uid == os.getuid()
            and stat.S_IMODE(s.st_mode) == 0o700, "run unprivileged in own private scratch (0700)")
    frozen, out, delivery, scratch = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    for path in (frozen, out, delivery, ROOT.parents[1]):
        require(not scratch.is_relative_to(path), "separate scratch required")
    work = Path(tempfile.mkdtemp(dir=scratch, prefix="binder."))
    print("Private run", work.name, flush=True)
    try:
        run(frozen, out, delivery, work)
    finally:
        for name in ("ramfs", "kernel"):
            (work / name).unlink(missing_ok=True)
