"""Check the minimal v179 data projection through Parcel on a simulated Android 16 runtime."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "android-lab")]
import host
import stage


def main(args):
    os.umask(0o077)
    if len(args) != 8:
        sys.exit("test.py FROZEN STOCK_OUT JOINT_CLASSES_ROOT BUILD CATALOG CACHE HOST_DEPS SCRATCH")
    frozen, stock, joint, build, catalog, cache, deps, scratch = [
        Path(p).resolve(strict=True) for p in args]
    scratch = host.private(scratch)
    host.require(not any(scratch.is_relative_to(p) for p in
                         [frozen, stock, joint, build, catalog, cache, deps]), "use separate scratch")
    with TemporaryDirectory(dir=scratch) as tmp:
        caps = stage.v.build(frozen, stock, build, catalog, cache, Path(tmp))
        host.run(frozen, deps, scratch, lambda out: stage.stage(joint, caps, out), stage.TEST)


if __name__ == "__main__":
    main(sys.argv[1:])
