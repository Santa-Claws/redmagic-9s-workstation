"""Offline negative checks for the host cache and isolation smoke test."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from artifacts import require, private, pinned
import host


def reject(a, path):
    try:
        a.read(path)
    except ValueError:
        return
    raise AssertionError("invalid artifact accepted")


def main():
    if len(sys.argv) != 4:
        sys.exit("test.py FROZEN HOST_DEPS SCRATCH")
    os.umask(0o077)
    frozen, deps, scratch = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    with TemporaryDirectory(dir=private(scratch)) as tmp:
        root = Path(tmp)
        archives = list(pinned())
        require(len(archives) == 30, "artifact count")
        for a in archives:
            item = root / a.name
            reject(a, item)
            item.symlink_to(deps / a.name)
            reject(a, item)
            item.unlink()
            item.write_bytes(b"")
            reject(a, item)
            item.write_bytes(b"x")
            reject(a, item)
            item.unlink()
    print("Rejected 120 missing, linked, empty and invalid archives.")
    host.run(frozen, deps, scratch,
             lambda output: (output / "LabTest.java").write_bytes((HERE / "LabTest.java.in").read_bytes()),
             "trial.LabTest")


if __name__ == "__main__":
    main()
