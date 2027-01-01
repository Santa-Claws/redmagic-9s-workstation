"""Run Android 16 host tests without access to the network, ADB or the user's home."""
import hashlib
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from artifacts import private, require, jars

ALL = "android-all-16-robolectric-13921718.jar"
DIGEST = "8b74a0a137330658d2f33f0dc715d42734f74ba8b2d7014fc2e95aa40d3f682d"
RUN = r"""
set -euo pipefail
mkdir classes
mapfile -d '' targets < <(find /src -name '*.java' -type f -print0 | sort -z)
javac -J-Xmx700m -proc:none -cp '/repo/*:/sdk/*:/src/deps' -d classes --source 21 --target 21 \
    "${targets[@]}"
exec java --add-exports=java.base/jdk.internal.access=ALL-UNNAMED \
    -Xmx1650m -XX:ActiveProcessorCount=4 -Duser.timezone=UTC -Duser.home=/tmp \
    -Drobolectric.offline=true -Drobolectric.dependency.dir=/sdk \
    -Drobolectric.usePreinstrumentedJars=false -Drobolectric.graphicsMode=LEGACY \
    -cp 'classes:/src/deps:/repo/*:/sdk/*' org.junit.runner.JUnitCore "$@"
"""


def run(frozen, cache, scratch, populate, *tests):
    require(tests and all(re.fullmatch(r"[a-zA-Z_][A-Za-z0-9_.]+", t) for t in tests),
            "expected test class names")
    cache, scratch = private(cache), private(scratch)
    require(not cache.is_relative_to(scratch) and not scratch.is_relative_to(cache), "separate cache")
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86"
    platform = frozen / "prebuilts/misc/common/robolectric/android-all" / ALL
    with platform.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == DIGEST, "Android 16 archive drift")
    with TemporaryDirectory(dir=scratch) as root:
        repo, source = Path(root) / "repo", Path(root) / "src"
        jars(cache, repo)
        source.mkdir(mode=0o700)
        populate(source)
        for item in source.rglob("*"):
            require(not item.is_symlink() and (item.is_dir() or
                    (item.is_file() and item.suffix in (".java", ".class"))), "unexpected input")
        args = ["/usr/bin/bwrap", "--unshare-user", "--uid", "0", "--gid", "0", "--unshare-net",
                "--unshare-pid", "--unshare-ipc", "--unshare-uts", "--new-session",
                "--die-with-parent", "--clearenv", "--ro-bind", "/usr", "/usr",
                "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
                "--symlink", "usr/lib", "/lib64", "--proc", "/proc", "--dev", "/dev",
                "--tmpfs", "/dev/shm", "--tmpfs", "/tmp", "--dir", "/home",
                "--setenv", "HOME", "/tmp", "--setenv", "JAVA_HOME", "/jdk",
                "--setenv", "PATH", "/jdk/bin:/usr/bin", "--setenv", "LANG", "C.UTF-8",
                "--ro-bind", jdk, "/jdk", "--ro-bind", platform, "/sdk/" + ALL,
                "--ro-bind", repo, "/repo", "--ro-bind", source, "/src", "--chdir", "/tmp",
                "--", "/usr/bin/bash", "-c", RUN, "offline", *tests]
        done = subprocess.run(args, check=False, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}, timeout=150)
        print(done.stdout, end="")
        require(done.returncode == 0 and re.search(r"^OK \([1-9][0-9]* tests?\)$", done.stdout, re.M),
                "Android host checks failed or no tests reported")
