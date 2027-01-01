"""Replay the SDK companion next to a clean, disabled framework and server build."""
from argparse import ArgumentParser
import os
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import overlay
from overlay import check, runner, protocol


def build(frozen, stock, host, companion, root):
    check(not root.is_relative_to(HERE.parents[2]) and not root.stat().st_mode & 0o077,
          "use private scratch outside the checkout")
    check(all(":" not in str(p) for p in (frozen, stock, host, companion, root)), "classpath separator")
    ref, work, build = (root / n for n in ("ref", "work", "build"))
    for path in (ref, work, build):
        path.mkdir(mode=0o700)
    tree = host / "overlay/tree"
    overlay.verify(tree, 312, overlay.BASE)
    runner.observer(frozen, stock, host, companion, ref, 7)
    runner.build(frozen, stock, host, ref, work, protocol, 7)
    protocol.validate(frozen, stock, companion, work)
    clean = dict(PATH="/usr/bin:/bin", HOME=str(root), TMPDIR=str(root), LC_ALL="C.UTF-8")
    run([sys.executable, "-IB", HERE.parent / "sdk-inert/build.py", frozen, stock, work,
         build / "core-unsigned.apk"], check=True, cwd=root, env=clean)
    overlay.stage(tree, work / "new-core", build / "tree", frozen)
    run(["/bin/bash", HERE / "compile.sh", frozen, stock, host, build],
        check=True, cwd=root, env=clean)
    from verify import examine
    examine(frozen, work, build)
    print("PASS disabled joint build. No signing, product changes or deployment.")


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "host", "companion"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--out", type=Path, help="optional fresh directory in private scratch")
    args = cli.parse_args()
    inputs = [p.resolve(strict=True) for p in (args.frozen, args.stock, args.host, args.companion)]
    if args.out is None:
        with TemporaryDirectory() as tmp:
            build(*inputs, Path(tmp).resolve(strict=True))
        return
    root = args.out
    check(root.is_absolute() and root.resolve() == root and not root.exists()
          and root.parent.stat().st_uid == os.getuid() and not root.parent.stat().st_mode & 0o077
          and all(not root.is_relative_to(p) for p in inputs + [HERE.parents[2]]),
          "choose a fresh path in private scratch outside inputs")
    root.mkdir(mode=0o700)
    build(*inputs, root)


if __name__ == "__main__":
    main()
