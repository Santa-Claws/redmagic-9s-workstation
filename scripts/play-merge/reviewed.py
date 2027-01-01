#!/usr/bin/env python3
"""Materialize a reviewed framework subset in a new private scratch child."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from trim import PIN, check, digest, read_tree
from hide_tags import repair

BEFORE_TRUST = "6fdf9447df3995e497557442817938ac91047f423e704e59bb0d8d80d09082a7"
REVIEWED = "1b1cafc6cb264abd4049edf890df0e7dbd04c3ed3fed271be9002f6099dea868"

PRE_ORDINARY = "ebaece6082d48f8d6f52083cc7c5301dc30daf983a60c47fee0db5e59dd65075"
PRE_PERMISSION = "c7ef30cf0e351541e2216a4a1330eb78d0b15edb67d13871f9c4fe2e4a003780"
RESULT = "30f244f0d41a23617ea635c7206ea5da053881e2e98b2afe100b315897b30ae8"


def write_new(files, dest):
    dest.mkdir(mode=0o700)
    for name, data in files.items():
        check(not Path(name).is_absolute() and ".." not in Path(name).parts, name)
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as f:
            f.write(data)


def generate(frozen, review, scratch, *, test_out=None):
    """Return a map of reviewed relative paths and contents. No signing inputs."""
    frozen, review, scratch = (Path(p).resolve(strict=True) for p in (frozen, review, scratch))
    check(not scratch.stat().st_mode & 0o077 and all(not scratch.is_relative_to(p)
          for p in (frozen, review, HERE.parents[1])), "Expected separate private scratch")
    inputs = read_tree(review)
    check(digest(inputs) == PIN, "Unexpected raw review")
    with TemporaryDirectory(dir=scratch) as temp:
        root = Path(temp) / "review"
        write_new(inputs, root)
        for step in ("trim", "appconf", "dynamite", "authority", "owner", "proxy", "trust", "link"):
            if step == "trust":
                check(digest(read_tree(root)) == BEFORE_TRUST, "Unexpected pre-trust tree")
                if test_out is not None:
                    run([sys.executable, "-IB", HERE / "trust-tests.py", frozen, test_out, root],
                        check=True)
            flags = ["--drop-config-api"] if step == "trim" else []
            run([sys.executable, "-IB", HERE / (step + ".py"), frozen, root, *flags], check=True)
        check(digest(read_tree(root)) == REVIEWED, "Unverified intermediate result")
        if test_out is not None:
            # Exercise both build variants before deliberately disabling role activation.
            identity = Path(temp) / "identity"
            identity.mkdir()
            run([sys.executable, "-IB", HERE / "identity.py", identity], cwd=root, check=True)
        for name in ("dormant", "installer_safety"):
            run([sys.executable, "-IB", HERE / (name + ".py"), frozen, root], check=True)
        check(digest(read_tree(root)) == PRE_ORDINARY, "Unexpected pre-isolation result")
        run([sys.executable, "-IB", HERE / "ordinary.py", frozen, root], check=True)
        check(digest(read_tree(root)) == PRE_PERMISSION, "Unexpected pre-permission result")
        if test_out is not None:
            run([sys.executable, "-IB", HERE / "permission-guard/test.py", frozen, root], check=True)
        run([sys.executable, "-IB", HERE / "permission-guard/guard.py", frozen, root], check=True)
        result = repair(read_tree(root))
        check(digest(result) == RESULT, "Unexpected reviewed tree " + digest(result))
        return result


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("Usage: reviewed.py FROZEN STAGE/review PRIVATE_SCRATCH BUILD_OUT")
    scratch = Path(sys.argv[3])
    files = generate(sys.argv[1], sys.argv[2], scratch, test_out=sys.argv[4])
    write_new(files, scratch / "review")
    check(read_tree(scratch / "review") == files, "Review staging mismatch")
