"""Run pinned standalone ART smoke tests on an offline, RAM-only ARM64 machine."""

import argparse
import gzip
from hashlib import sha256
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
STOCK = "516a1dee9077cbe45ffb8c9af82a54448d220ecb87c51278b54f16b90530420a"
DALVIK = "71d27a427bdc55f062c9547b0871a097e2a0deaa0033f91e9a4c2504ffa2a911"
RECEIPT = "dec90bc97ee0e3932241cd67ea2130b488c7907ce6d2b8605fadff216a166886"
KERNEL = "518c33e1ffd4cd682ecf7eebbb0bf0ca1f6111876cd126fde57e3c9834726d1a"
D8 = "a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc"
CLANG = "299652998a01e2ecd22b743b62e63311662ed05a9aabf6cd329e85f43fc65089"
SDK = "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a"


def checked(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"review changed input {path.name}")
    return data


def verify(lines, scenario):
    markers = ["ART-SMOKE DEX Dalvik aarch64", "ART-SMOKE type android.app.ActivityThread",
               "ART-SMOKE type android.content.pm.ApplicationInfo"]
    if scenario != "dalvik":
        markers.insert(1, "ART-SMOKE PARCEL OK uid=10000 sdk=36 stopped=both")
        markers.append("ART-SMOKE type android.os.Parcel")
    if scenario == "receipt":
        markers.extend(["ART-SMOKE type android.app.StartupProbe",
                        "TIRO_STARTUP_OK cases=16", "ART-SMOKE receipt returned"])
    markers.append("ART-SMOKE child-ok")
    it = iter(lines)
    for marker in markers:
        if lines.count(marker) != 1 or marker not in it:
            raise ValueError(f"unexpected guest result at {marker}")
    if any("ART-SMOKE failed" in line or "FATAL EXCEPTION" in line or
           "Kernel panic" in line for line in lines):
        raise ValueError("guest failure")
    print(*markers, sep="\n")


def run(frozen, out, work, scenario, dex):
    sdk = frozen / "prebuilts/sdk/36/public/android.jar"
    d8 = out / "host/linux-x86/framework/d8.jar"
    clang = frozen / "prebuilts/clang/host/linux-x86/clang-r574158/bin/clang"
    kernel = frozen / "prebuilts/qemu-kernel/arm64/6.12/kernel-6.12-gz"
    for path, digest in ((sdk, SDK), (d8, D8), (clang, CLANG)):
        checked(path, digest)
    if scenario == "receipt":
        if dex.name != "startup.dex" or dex.is_symlink() or not dex.is_file():
            raise ValueError("expected reviewed startup.dex")
        (work / "startup.dex").write_bytes(checked(dex, RECEIPT))
    (work / "kernel").write_bytes(gzip.decompress(checked(kernel, KERNEL)))
    shutil.copyfile(HERE / "init.c", work / "init.c")
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    env = dict(PATH=f"{jdk}:/usr/bin:/bin", HOME=str(work), TMPDIR=str(work),
               LANG="C.UTF-8", SCENARIO=scenario, APP=str(int(scenario != "dalvik")),
               tp=str(out / "target/product/tiro"), cc=str(clang))

    def execute(*cmd, output=subprocess.PIPE):
        return subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL,
                              stdout=output, stderr=subprocess.STDOUT if output != subprocess.PIPE
                              else None, timeout=110, check=True).stdout

    execute("javac", "-proc:none", "-source", "17", "-target", "17", "-Xlint:-options",
            "-cp", sdk, "-d", ".", HERE / "Smoke.java")
    execute("java", "-Xmx384m", "-cp", d8, "com.android.tools.r8.D8",
            "--min-api", "36", "--output", ".", "Smoke.class")
    inputs = execute("python3", "-IB", HERE / "pack.py")
    inventory = b"".join(sorted(inputs.splitlines(keepends=True)))
    (work / "inventory").write_bytes(inventory)
    if sha256(inventory).hexdigest() != (DALVIK if scenario == "dalvik" else STOCK):
        raise ValueError("stock Android dependencies changed")
    with (work / "console.log").open("xb") as log:
        execute("/usr/bin/qemu-system-aarch64", "-machine", "virt,accel=tcg",
                "-cpu", "max", "-smp", "2", "-m", "4096M", "-kernel", "kernel",
                "-initrd", "ramfs", "-append", "console=ttyAMA0 panic=1 quiet",
                "-nodefaults", "-no-user-config", "-nic", "none", "-display", "none",
                "-serial", "stdio", "-monitor", "none", "-no-reboot", output=log)
    verify((work / "console.log").read_text(errors="replace").splitlines(), scenario)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("scenario", choices=["dalvik", "parcel", "receipt"])
    parser.add_argument("--dex", type=Path)
    args = parser.parse_args()
    if (args.scenario == "receipt") != bool(args.dex):
        parser.error("only receipt requires --dex startup.dex")
    os.umask(0o077)
    s = args.scratch.lstat()
    if (not os.getuid() or not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid()
            or stat.S_IMODE(s.st_mode) != 0o700):
        parser.error("run unprivileged in own private scratch (0700)")
    scratch = args.scratch.resolve()
    frozen, out = args.frozen.resolve(), args.out.resolve()
    if any(scratch.is_relative_to(path) for path in (frozen, out, HERE.parents[3])):
        parser.error("scratch must be outside source, output and public repo")
    work = Path(tempfile.mkdtemp(dir=scratch, prefix=args.scenario + "."))
    print("Private run", work.name, flush=True)
    try:
        run(frozen, out, work, args.scenario, args.dex)
    finally:
        for name in ("ramfs", "kernel"):
            (work / name).unlink(missing_ok=True)
