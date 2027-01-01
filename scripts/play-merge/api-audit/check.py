"""Read-only preview API delta test. No Android build, Metalava or symbol analysis."""
import hashlib
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import reviewed

PIN = "30f244f0d41a23617ea635c7206ea5da053881e2e98b2afe100b315897b30ae8"
CORE = "frameworks/base/core/"
FILES = {
    "public": (CORE + "api/current.txt", "822ca8d406f1d5f35ac5115fa673c13723aab1d5941b117627cbea25e75b3c48"),
    "system": (CORE + "api/system-current.txt", "685dfdba4bf00e2021267b1dd4272e78770fc8e3e6cef32b191b775a39cca43f"),
    "module-lib": (CORE + "api/module-lib-current.txt", "c16fef9d950d855c49f2ac888452b9ab01805a6edec6bd3e1422be8bc120706d"),
    "libcore": ("libcore/api/module-lib-current.txt", "06787409de3f0cb6bb4b47588d0e06e631bf46927d3abaefc84749e6f0a88076"),
}


def declarations(data):
    out = set()
    owner = package = ""
    for line in data.decode().splitlines():
        if line.startswith("package "):
            package = line.split()[1]
        elif line.startswith("  ") and not line.startswith("   ") and line.endswith(" {"):
            match = re.search(r"(?:class|interface|enum) ([\w.]+)", line)
            if not match:
                raise ValueError(line)
            owner = package + "." + match[1]
            out.add((owner, line))
        elif line.startswith("    "):
            out.add((owner, line))
    return out


def normalized(s):
    return re.sub(r"\b(?:\w+\.)+(?=\w)", "", s.replace("...", "[]")).replace(" ", "")


def symbol(surface, owner, line):
    prefix = surface + " " + owner
    if line.endswith(" {"):
        return prefix
    line = re.sub(r"@\w+(?:\([^)]*\))? ", "", line.strip())
    if line.startswith(("field ", "enum_constant ")):
        typ, name = line.split(" = ")[0].rstrip(";").split()[-2:]
        return prefix + "#" + name + ":" + normalized(typ)
    if not line.startswith(("method ", "ctor ")):
        raise ValueError(line)
    head, sep, args = line.removesuffix(");").partition("(")
    if not sep:
        raise ValueError(line)
    if line.startswith("ctor "):
        return prefix + "#<init>(" + normalized(args) + ")"
    typ, name = head.split()[-2:]
    return prefix + "#" + name + "(" + normalized(args) + "):" + normalized(typ)


def signatures(frozen, files):
    added, removed = set(), set()
    for surface, (path, digest) in FILES.items():
        before = (frozen / path).read_bytes()
        after = files[path]
        if hashlib.sha256(before).hexdigest() != digest:
            raise ValueError(f"unexpected frozen {path}")
        if surface in ("public", "libcore"):
            if before != after:
                raise ValueError(f"unexpected change to {path}")
            continue
        old, new = declarations(before), declarations(after)
        for changes, output in ((new - old, added), (old - new, removed)):
            for owner, line in changes:
                key = symbol(surface, owner, line)
                if key in output:
                    raise ValueError(f"ambiguous declaration {key}")
                output.add(key)
    # The system file needs a header for an existing public class's new methods.
    added.remove("system android.os.BaseBundle")
    return added, removed


def parse(work, root, paths):
    sources = [root / name for name in paths if (root / name).is_file()]
    lines = subprocess.check_output(
        ["java", "-Xmx512m", "-cp", work, "Surface", *sources], text=True).splitlines()
    result = set()
    for line in lines:
        owner, sep, member = line.partition("#")
        result.add(owner + sep + normalized(member))
    return result


def compare(expected, actual):
    if expected != actual:
        raise ValueError(f"signature only {sorted(expected - actual)} "
                         f"Java only {sorted(actual - expected)}")


def main(frozen, stage, scratch):
    files = reviewed.generate(frozen, stage, scratch)
    if reviewed.digest(files) != PIN:
        raise ValueError("preview revision changed")
    added, removed = signatures(frozen, files)
    paths = sorted(k for k in files if k.endswith(".java")
                   and k.startswith((CORE + "java/android/", "libcore/")))
    with TemporaryDirectory(dir=scratch) as temp:
        work = Path(temp)
        root = work / "sources"
        reviewed.write_new({k: files[k] for k in paths}, root)
        subprocess.run(["javac", "-proc:none", "-d", work, HERE / "Surface.java"], check=True)
        before = parse(work, frozen, paths)
        after = parse(work, root, paths)
    source_added = after - before
    for cls in ("android.app.StorageScope", "android.content.pm.GosPackageState"):
        for override in ("equals(Object):boolean", "hashCode():int"):
            source_added.remove("system " + cls + "#" + override)
    compare(added, source_added)
    compare(removed, before - after)
    for api in ("public", "system", "module-lib"):
        symbols = [key for key in added if key.startswith(api + " ")]
        types = sum("#" not in key for key in symbols)
        print(f"{api} added {types} types and {len(symbols)-types} members")
    print(f"Removed or moved {sorted(removed)}")
    print(f"Matched visible declaration deltas across {len(paths)} Java files. AST check only.")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("Usage: check.py FROZEN STAGE/review PRIVATE_SCRATCH")
    main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
