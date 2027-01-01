"""Exercise the staged Settings handlers against Android 16 without a phone."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "android-lab"))
import host

base = runpy.run_path(str(HERE.parent / "owner-access/stage.py"))
TEST = "com.android.settings.applications.OwnerAccessTest"


def populate(frozen, out):
    # Check the AppCompat queue ordering relied on by the platform dialog surrogate.
    path = frozen / ("prebuilts/sdk/current/androidx/m2repository/androidx/appcompat/appcompat/"
                     "1.8.0-alpha01/appcompat-1.8.0-alpha01-sources.jar")
    host.require(sha256(path.read_bytes()).hexdigest() ==
                 "05f6adfabe5f57bb68ce9da846ef75e62ef9bef21cb77b11305c4c23de5453b2",
                 "review AppCompat")
    with ZipFile(path) as archive:
        controller = archive.read("androidx/appcompat/app/AlertController.java").decode()
    host.require(controller.index("m.sendToTarget();") <
                 controller.index("mHandler.obtainMessage(ButtonHandler.MSG_DISMISS_DIALOG"),
                 "review button ordering")
    with TemporaryDirectory(dir=out.parent) as directory:
        overlay = Path(directory) / "overlay"
        base["stage"](frozen / "packages/apps/Settings", overlay)
        source = (overlay / base["SCREEN"]).read_text()
    click = source[source.index("    @Override\n    public void onClick(View v)"):
                   source.index("    private boolean isMoveInProgress()")]
    body = source[source.index("    private void refreshGrantedUriPermissions()"):
                  source.index("    @Override\n    protected AlertDialog createDialog(")]
    screen = (HERE / "Screen.java.in").read_text()
    screen = base["replace"](screen, "    // STAGED", click + body)
    (out / "Screen.java").write_text(screen)
    (out / "OwnerAccessTest.java").write_bytes((HERE / "OwnerAccessTest.java").read_bytes())


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("test.py FROZEN HOST_INPUT SCRATCH")
    os.umask(0o077)
    frozen, deps, scratch = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    host.require(not scratch.is_relative_to(frozen), "separate scratch")
    host.RUN = base["replace"](host.RUN, "-Xmx1650m", "-Xmx768m")
    host.run(frozen, deps, scratch, lambda out: populate(frozen, out), TEST)
