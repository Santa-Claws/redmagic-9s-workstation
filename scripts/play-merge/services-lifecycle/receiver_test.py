# SPDX-License-Identifier: Apache-2.0
"""Replay a derivative of the disabled Android 16 SDK receiver entirely offline."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SDK = HERE.parent / "services-sdk"
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "android-lab")]
from receiver import adapt, ORIGINAL
import host

PKG = "app.grapheneos.gmscompat"
APP = Path(PKG.replace(".", "/"))
SERVICE = Path("receiver") / APP / "GmsCompatService.java"
PIN = "827283112a0ff197015236df4d2a11d5f367ec4d25971ffb111b0246c6d7ad61"


def check(ok):
    if not ok:
        raise ValueError("review lifecycle inputs")


def pin(path, digest):
    check(path.is_file() and not path.is_symlink() and sha256(path.read_bytes()).hexdigest() == digest)
    return path


def stage(build):
    pin(SDK / SERVICE.name, ORIGINAL)
    pin(SDK / "AndroidManifest.xml", "dd56cdf1b92649eca530d7dfe39395f6b02cd22a02f721b25f14c4f9cb683d62")
    pin(build / "tree.txt", "f5e349e770648fff624f4bf415c70b7a58cdfb032695d11b8b2bb11568daff9b")
    files = {}
    for role in ("caller", "receiver"):
        for path in sorted((build / role).rglob("*.java")):
            check(path.resolve() == path)
            files[path.relative_to(build)] = path.read_bytes()
    data = "".join(f"{name} {sha256(raw).hexdigest()}\n" for name, raw in files.items())
    check(len(files) == 11 and sha256(data.encode()).hexdigest() == PIN)
    original = files[SERVICE]
    try:
        adapt(original + b" ")
    except ValueError:
        pass
    else:
        raise ValueError("source mutation accepted")
    files[SERVICE] = adapt(original)
    check(sha256(files[SERVICE]).hexdigest() ==
          "6c43c1c7ebf2b31587ad4b54eb7aae70a272761d5c6f06fbfe05c5028dd037a4")
    return files


def write(root, name, raw):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(raw)
    return path


def compile_sdk(frozen, system, files, tmp):
    sdk = pin(frozen / "prebuilts/sdk/36/public/android.jar",
              "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    pin(system / "lib/modules", "2ada6a6722c34e8061085d402088b907809575dafa36c73ef2e08ca29e37399a")
    sources = [write(tmp, name, raw) for name, raw in files.items() if name.parts[0] == "receiver"]
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    pin(jdk / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    dest = tmp / "classes"
    subprocess.run([jdk / "javac", "-J-Xmx450m", "-J-XX:ActiveProcessorCount=2", "-J-XX:-UsePerfData",
                    "-J-Djava.io.tmpdir=" + str(tmp), "-proc:none", "-source", "17", "-target", "17",
                    "--system", system, "-sourcepath", "", "-cp", sdk, "-d", dest, *sources],
                   cwd=tmp, check=True, timeout=90, env={"PATH": "/usr/bin:/bin", "HOME": str(tmp)})
    classes = list((dest / APP).glob("GmsCompatService*.class"))
    check(len(classes) == 2)
    payload = b"".join(p.read_bytes() for p in classes)
    check(all(word in payload for word in [b"onDestroy", b"onUnbind", b"retire", b"requireRole",
                                           b"enforceNoDataAvail", b"Snapshot", b"Request"]))
    check(not any(word in payload for word in [b"linkToDeath", b"startService", b"bindService",
                                               b"startForeground", b"registerReceiver", b"android/util/Log",
                                               b"robolectric", b"duringRead", b"RetireTest"]))
    print("SDK 36 compiled", len(sources), "receiver sources", sha256(files[SERVICE]).hexdigest())


def run(frozen, system, build, deps, scratch):
    files = stage(build)
    with TemporaryDirectory(dir=scratch) as tmp:
        compile_sdk(frozen, system, files, Path(tmp))

    def controls(dest, simulated):
        for name, raw in files.items():
            if simulated and name.stem in {"Snapshot", "SdkIdentity", "PinnedHolder", "GmsCompatConfigParser"}:
                continue
            write(dest, name.relative_to(name.parts[0]), raw)
        if simulated:
            baseline = pin(build / SERVICE, ORIGINAL).read_bytes()
            write(dest, APP / "BaselineService.java", baseline.replace(b"GmsCompatService", b"BaselineService"))
            original = pin(SDK / "ExchangeTest.java.in",
                           "c027d6ffe50a49d6622483e9cf7152f97a3f53b563e57eff122b3994253ca748").read_text()
            fixture = original.replace("static boolean fail;", "static boolean fail; static Runnable duringRead;")
            fixture = fixture.replace("reads++;", "reads++; if (duringRead != null) duringRead.run();")
            write(dest, APP / "ExchangeTest.java", fixture.encode())
            write(dest, APP / "RetireTest.java", (HERE / "RetireTest.java.in").read_bytes())
        else:
            write(dest, APP / "ClosedTest.java", (SDK / "ClosedTest.java.in").read_bytes())
            write(dest, APP / "RetireClosedTest.java", (HERE / "RetireClosedTest.java.in").read_bytes())

    host.run(frozen, deps, scratch, lambda path: controls(path, False),
             PKG + ".ClosedTest", PKG + ".RetireClosedTest")
    host.run(frozen, deps, scratch, lambda path: controls(path, True),
             PKG + ".ExchangeTest", PKG + ".RetireTest")


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 6:
        raise SystemExit("receiver_test.py FROZEN SDK_JAVA_BASE_SYSTEM SDK_BUILD HOST_DEPS SCRATCH")
    args = [Path(arg).resolve(strict=True) for arg in sys.argv[1:]]
    check(not any(args[-1].is_relative_to(root) for root in args[:-1]))
    run(*args[:-1], host.private(args[-1]))
