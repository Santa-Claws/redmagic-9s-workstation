"""Android 16 metadata checks at the two sides of component loading. Offline only."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BOUND = HERE.parent / "sdk-bound-state"
entry = BOUND / "test.py"
if sha256(entry.read_bytes()).hexdigest() != "8ebf9de7dbe271cad23ea749539715a7e30e991127d5da910648484d6e5f863d":
    raise ValueError("review bind helpers")
bound = run_path(str(entry))
pin, check = bound["verify"], bound["require"]
pin(BOUND / "OwnerBind.java", "bcddec7196ced35d677f8881fa9425c769db3949e266fe2ee71d549612e5f724")
pin(BOUND / "BoundStateTest.java.in", "f741d16d2c3863525084290bd8c2178b46ce3b8e10ed0e88ea4995b8d80764fc")


def augment(frozen, stock, root, env, template, identity):
    base = stock / "soong/.intermediates"
    # The parent checks all three tool and platform inputs before calling this test extension.
    system = base / "build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system"
    fw = base / "frameworks/base/framework-minus-apex/android_common/combined/framework.jar"
    java = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    out = root / "compiled"
    subprocess.run([java / "javac", "-proc:none", "--system", system, "-sourcepath", "",
                    "-cp", str(out) + os.pathsep + str(fw), "-J-Xmx384m", "-XDstringConcat=inline",
                    "-d", out, HERE / "EarlyLaunch.java"], env=env, check=True, timeout=60)
    refused = "assertFalse(OwnerBind.eligible(changed, f.loaded, f.uid, 0, process, f.name, true));"
    anchor = "    @Test public void refuseAtypicalBindsBeforeLookup()"
    check(template.count(anchor) == template.count(refused) == 1, "changed fixture")
    template = template.replace(refused, refused + """
                if (MERGED) {
                    assertNull(EarlyLaunch.capture(changed, f.uid, 0, process, true));
                    var e = EarlyLaunch.capture(data, f.uid, 0, process, true);
                    assertNotNull(e);
                    assertFalse(e.matches(changed, f.loaded, f.uid, 0, process, true));
                }""")
    return template.replace(anchor, (HERE / "LaunchTest.java.in").read_text() + "\n" + anchor)


if __name__ == "__main__":
    if len(sys.argv) != 7:
        sys.exit("test.py FROZEN STOCK_OUT OVERLAY_TREE CATALOG HOST_DEPS SCRATCH")
    os.umask(0o077)
    bound["trial"](*(Path(v).resolve(strict=True) for v in sys.argv[1:]),
                   server=augment, companion=1011)
