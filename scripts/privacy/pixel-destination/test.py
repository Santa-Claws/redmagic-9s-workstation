"""Offline Android 16 tests, no APK output."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "android-lab"))
import host

sources = [*sorted((HERE.parent / "pixel-share/src").glob("*.java")), HERE / "Destination.java"]


def stage(dst, tests=True):
    for source in sources:
        text = source.read_text()
        if source.name == "CopyProvider.java":
            host.require(sha256(text.encode()).hexdigest() ==
                         "e199ebfc9f89df2cab22a821a83be8aaebab1f75c32406f43934cecb6ab5bc2f",
                         "review provider drift")
            guard = (HERE / "ProviderGuard.java.in").read_text()
            text = text.replace("    private static Uri active;", guard + "    private static Uri active;")
            text = text.replace("active = null;", "active = null; direct = null; recipientUid = -1;")
            text = text.replace("size(uri) > 0 ? MIME", "allows(uri) ? MIME")
            text = text.replace('!"r".equals(mode) || size(uri) <= 0', '!"r".equals(mode) || !allows(uri)')
            text = text.replace("int n = size(uri);", "int n = allows(uri) ? size(uri) : -1;")
            host.require(text.count("allows(uri)") == 3, "provider checks missing")
        (dst / source.name).write_text(text)
    if tests:
        test = HERE / "DestinationTest.java"
        (dst / test.name).write_bytes(test.read_bytes())


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 4:
        sys.exit("test.py FROZEN HOST_DEPS SCRATCH")
    frozen, deps, scratch = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
    scratch = host.private(scratch)
    host.require(not any(scratch.is_relative_to(p) for p in (frozen, deps, HERE.parents[2])),
                 "use dedicated private scratch")
    sdk = frozen / "prebuilts/sdk/36/public/android.jar"
    host.require(sha256(sdk.read_bytes()).hexdigest() ==
                 "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a", "SDK drift")
    core = sdk.parent / "core-for-system-modules.jar"
    host.require(sha256(core.read_bytes()).hexdigest() ==
                 "4afd3df39082ca1ca32a1effeaff7971d878e75bd01a68a4205c105deec4c559", "core drift")
    javac = frozen / "prebuilts/jdk/jdk21/linux-x86/bin/javac"
    with TemporaryDirectory(dir=scratch) as tmp:
        stage(Path(tmp), tests=False)
        subprocess.run([javac, "-J-XX:-UsePerfData", "-J-Xmx256m", "-J-Djava.io.tmpdir=" + tmp,
                        "-proc:none", "-source", "8", "-target", "8", "-bootclasspath", f"{sdk}:{core}",
                        "-cp", sdk, "-d", tmp, *sorted(Path(tmp).glob("*.java"))], cwd=tmp, timeout=60, check=True,
                       env={"HOME": tmp, "LANG": "C.UTF-8", "TMPDIR": tmp, "PATH": "/usr/bin:/bin"})
    host.run(frozen, deps, scratch, stage, "org.redmagicworkstation.pixelshare.DestinationTest")
