"""Run Android 16 confirmation lifecycle tests with simulated policy and app state."""
from pathlib import Path
import os
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / "android-lab")]
import host
import stage

if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 4:
        sys.exit("test.py FROZEN HOST_DEPS SCRATCH")
    frozen, deps, scratch = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    host.require(not scratch.is_relative_to(frozen), "use separate scratch")
    host.run(frozen, deps, scratch, lambda out: stage.stage(frozen, out), stage.TEST)
