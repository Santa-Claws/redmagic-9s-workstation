"""Run a read-only Android 16 install-source observation against signed 1011 clusters."""
from pathlib import Path
import os
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
server = runpy.run_path(str(HERE.parent / "sdk-bound-server/test.py"))
require, verify = server["require"], server["verify"]


def stage(frozen, stock, root, env, template, identity):
    template = server["compile_trial"](frozen, stock, root, env, template, identity)
    pm = frozen / "frameworks/base/services/core/java/com/android/server/pm"
    verify(pm / "Computer.java", "315ba40c4b9a1b6bbc33d707334d2a735b977d33d6c34cc24e3cdfcdfcc2f22b")
    verify(pm / "ComputerEngine.java", "b6c8a328ed9e40683a92e0641de9961d3080307000ab9475db12cffc843b8147")
    verify(pm / "PackageManagerService.java", "0863ab42cfbdb4fecd45bf3f2a1a1a647b1f8936ffe723c9fda68e63e64bc981")
    base = stock / "soong/.intermediates"
    system = base / "build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system"
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    cp = os.pathsep.join((str(root / "compiled"), server["service_path"](stock, base)))
    staged = root / "source-review"
    src = HERE / "OwnerInstallReview.java"
    bridge = HERE / "SourceBridge.java"
    subprocess.run([jdk / "javac", "-proc:none", "--system", system, "-sourcepath", "", "-cp", cp,
                    "-J-Xmx900m", "-source", "21", "-target", "21", "-d", staged, src, bridge],
                   env=env, cwd=root, check=True, timeout=60)
    for item in staged.rglob("*.class"):
        rel = item.relative_to(staged)
        require(str(rel.parent) == server["AM"].rstrip("/")
                and item.stem.split("$")[0] in ("OwnerInstallReview", "SourceBridge"), "unexpected type")
        with (root / "compiled" / rel).open("xb") as dest:
            dest.write(item.read_bytes())
    require(template.rstrip().endswith("\n}"), "unexpected host test")
    return template.rstrip()[:-1] + (HERE / "SourceTest.java.in").read_text() + "}\n"


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 7:
        sys.exit("test.py FROZEN STOCK_OUT OVERLAY_TREE CATALOG HOST_DEPS SCRATCH")
    server["client"]["trial"](*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]),
                              server=stage, companion=1011)
