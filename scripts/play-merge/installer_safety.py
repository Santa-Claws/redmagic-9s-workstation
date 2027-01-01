#!/usr/bin/env python3
"""Restore Lineage installer boundaries in a disposable Play review tree."""
from hashlib import sha256
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from appconf import run_stage
from trim import check

BASE = "frameworks/base/"
RESTORE = {
    BASE + "services/core/java/com/android/server/SystemConfig.java": (
        "87df524a00bfa0c85d35577befeeda73de2960c47df511f0a275c9194eda7c63",
        "180d2c22994fac8ba127d5792806d43741868a9c860d5331c89e5a57e9615ce9",
    ),
    BASE + "services/core/java/com/android/server/StorageManagerService.java": (
        "c1478a7f7d65dfca5122b530ed13e0c515166a17fab75dd6311682ed8cd17d3f",
        "daa895d645be257f5a2b7ad97a908768eb214d14c669395a789af1c659326553",
    ),
    BASE + "packages/PackageInstaller/Android.bp": (
        "b60d8e22b61972a51f167ad659d591f4571afe2569cf632d82f95937dda34065",
        "604e222062b5a0a9f18f4fd9c00448e12a8cde6e7148642c91492a0243664b4f",
    ),
    BASE + "services/core/java/com/android/server/pm/ComputerEngine.java": (
        "abbdb44f1d4a2019d10f7af67fba0111bd95ef27d614c79b29100ed822e0cee3",
        "b6c8a328ed9e40683a92e0641de9961d3080307000ab9475db12cffc843b8147",
    ),
}
CLIENT = BASE + "core/java/android/content/pm/PackageInstaller.java"
CLIENT_SHA = "06e8e0ff34a987e3d3e259c4ac728e4831c5f47b1639644440a1a17f28596cc3"
DEFAULT = b"""            if (GmsCompat.isPlayStore()) {
                // called here instead of in createSession() to give Play Store a chance to override
                setRequireUserAction(USER_ACTION_NOT_REQUIRED);
            }
"""


def transform(frozen, before):
    after = before.copy()
    for name, (review_sha, stock_sha) in RESTORE.items():
        check(name in before and sha256(before[name]).hexdigest() == review_sha, name)
        path = frozen / name
        check(path.is_file() and not path.is_symlink(), name)
        data = path.read_bytes()
        check(sha256(data).hexdigest() == stock_sha, "frozen " + name)
        after[name] = data

    check(CLIENT in before and sha256(before[CLIENT]).hexdigest() == CLIENT_SHA, CLIENT)
    client = before[CLIENT]
    check(client.count(DEFAULT) == 1, "changed Store user-action default")
    client = client.replace(DEFAULT, b"")
    gate = b"if (GmsCompat.isPlayStore()) {"
    check(client.count(gate) == 4, "changed Store installer hooks")
    after[CLIENT] = client.replace(gate, b"if (GmsCompat.isEnabled() && GmsCompat.isPlayStore()) {")
    return after


if __name__ == "__main__":
    run_stage(transform, __doc__)
