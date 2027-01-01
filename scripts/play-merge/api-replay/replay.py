#!/usr/bin/env python3
"""Replay four frozen non-updatable Android API edges in a temporary namespace."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from shutil import copyfile
import subprocess
import sys
from tempfile import mkdtemp

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "api-graph"))
import extract
sys.path.insert(0, str(HERE))
import boundary
import restricted
import standalone
sys.path.insert(0, str(HERE.parent / "graph"))
import run as graph

EXTRA = {
    "lib64/libc++.so": "aab89aa18f9bec8e01c632b4230f4544fb6128b5d3df7ce6971c52b8c77bb11c",
    "bin/sbox": "406fccce4bbd9dab70c130a5eac487ed72dc02881bccb3284fe4041155ae13dd",
    "bin/aidl": "2f7c4260143406ab7feb9cf7e27fd6746f512b71250d30e76d271a9f0dcf6324",
    "bin/soong_zip": "61509c29be61242916c347f977d8a1345fecde363b0b55275e380a1a1d84b6ec",
}
BASE = Path("out/soong/.intermediates/frameworks/base/api")
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}


def check(ok, message):
    if not ok:
        raise SystemExit("API replay refused: " + message)


def check_internal_graph(parent, files, manifest):
    graph.private(parent)
    check(extract.regular(parent, "tmp/graph-completed").read_bytes() == b"graph completed\n",
          "missing graph completion")
    check(extract.regular(parent, "profile").read_text() == sha256(manifest).hexdigest() + "\n",
          "graph was generated for another source selection")
    check(extract.regular(parent, "narrow/inventory.json").read_bytes() == manifest,
          "graph inventory changed")
    check(boundary.preview.tree_entries(parent / "narrow/tree") == files,
          "graph layer changed")


def selection(a):
    if a.joint:
        from joint import Joint
        return Joint(a.joint, a.source, a.preview, a.xml, a.stock_out, a.graph_out,
                     a.scratch, HERE.parents[2])
    if a.internal or a.restricted or a.standalone:
        return standalone if a.standalone else restricted if a.restricted else boundary
    return None


def preflight(a):
    graph.inputs(a.source, a.preview, a.xml, a.scratch)
    profile = selection(a)
    if profile:
        check_internal_graph(a.graph_out.parent, *profile.verify(a.source, a.preview))
    for folder in (a.graph_out, a.stock_out):
        check(folder.name == "out" and folder.is_dir(), "expected out directory")
        for path in (a.source, a.preview, a.scratch, a.xml, HERE.parents[2]):
            check(not (path.is_relative_to(folder) or folder.is_relative_to(path)),
                  "overlapping inputs")
    check(a.graph_out != a.stock_out, "expected distinct build graphs")
    for name, pin in EXTRA.items():
        tool = extract.regular(a.stock_out, "host/linux-x86/" + name)
        check(sha256(tool.read_bytes()).hexdigest() == pin, "host tool mismatch " + name)
    subprocess.run(["/usr/bin/bash", "--noprofile", "--norc", "-n", HERE / "namespace.bash"],
                   env=ENV, stdin=subprocess.DEVNULL, check=True)
    after = extract.load(a.graph_out, a.stock_out, a.source, a.preview,
                         standalone=a.standalone, joint=bool(a.joint))
    if a.control:
        after = {key: extract.parse(a.stock_out, key, stock=True) for key in after}
    for edge in after.values():
        check(len(edge.aidl_groups) == 47 and edge.aidl_groups == after["public"].aidl_groups and
              edge.aidl_flags == after["public"].aidl_flags, "nonuniform AIDL plan")
    return after


def prepare(work, stock, surfaces):
    for folder in ("extras/out", "tmp", "home", "out", "root", "etc"):
        (work / folder).mkdir(parents=True)
    (work / "etc/passwd").write_text("build:x:0:0:Build:/home/build:/bin/bash\n")
    (work / "etc/group").write_text("build:x:0:\n")
    names = {"out/host/linux-x86/" + name for name in EXTRA}
    public = surfaces["public"]
    for edge in surfaces.values():
        check(public.aidl_groups == edge.aidl_groups and public.aidl_flags == edge.aidl_flags,
              "AIDL inputs are not interchangeable")
        module = BASE / edge.module / "android_common"
        folder = work / module
        folder.mkdir(parents=True)
        copyfile(edge.manifest, folder / "metalava.sbox.textproto")
        (folder / "everything.metalava.rsp").write_bytes(" ".join(edge.rsp).encode("ascii"))
        rebuilt = {str(module / f"gen/aidl/aidl{i}.srcjar") for i in range(len(edge.aidl_groups))}
        check(rebuilt <= set(edge.generated), "missing Binder archive reference")
        names.update(set(edge.generated) - rebuilt)
    for name in sorted(names):
        check(name.startswith("out/"), "expected generated file")
        src = extract.regular(stock, name[4:])
        dest = work / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        check(not dest.exists(), "input collision")
        copyfile(src, dest)
        dest.chmod(0o700 if name.startswith(extract.BIN) else 0o600)
    (work / "plan.json").write_text(json.dumps({
        "modules": [v.module for v in surfaces.values()],
        "groups": public.aidl_groups, "flags": public.aidl_flags,
    }))


DIAGNOSTIC = re.compile(
    rb"(frameworks/base/[a-zA-Z0-9_/.-]+\.java):([1-9][0-9]{0,7}): ((?:warning|error): [^\r\n]+)(\r?\n?)"
)


def moved_diagnostics(old, new, source, layer):
    """Only relocate the same report entry to an identical block of source."""
    a, b = old.splitlines(True), new.splitlines(True)
    if len(a) != len(b) or layer is None:
        return None
    cache = {}
    shifts = 0
    for left, right in zip(a, b):
        if left == right:
            continue
        before, after = DIAGNOSTIC.fullmatch(left), DIAGNOSTIC.fullmatch(right)
        if (not before or not after or before[1] != after[1] or
                before.groups()[2:] != after.groups()[2:]):
            return None
        name = before[1].decode("ascii")
        if name not in cache:
            if ".." in Path(name).parts or Path(name).as_posix() != name:
                return None
            for root in (source, layer):
                path = root / name
                if not path.is_file() or path.resolve() != path:
                    return None
            cache[name] = [(root / name).read_bytes().splitlines(True) for root in (source, layer)]
        previous, candidate = cache[name]
        i, j = int(before[2]) - 1, int(after[2]) - 1
        if i >= len(previous) or j >= len(candidate):
            return None
        preceding = (min(i, j) >= 2 and
                     previous[i-2:i+1] == candidate[j-2:j+1])
        following = (i+2 < len(previous) and j+2 < len(candidate) and
                     previous[i:i+3] == candidate[j:j+3])
        if not (preceding or following):
            return None
        shifts += 1
    return shifts


def normalized(path, raw, prefix):
    if path.name.endswith("_baseline.txt"):
        return re.sub(rb"(?m)^([A-Za-z]+: )" + re.escape(prefix) +
                      rb"/soong/\.temp/sbox/([a-f0-9]{40})/",
                      rb"\1<workspace>/out/soong/.temp/sbox/\2/", raw)
    return raw


def compare(stock, work, source, surfaces, layer=None):
    differences = 0
    for kind, edge in surfaces.items():
        prefix = "" if kind == "public" else kind + "-"
        changed = []
        for name in edge.outputs:
            actual = work / name
            original = extract.regular(stock, name[4:]).read_bytes()
            if not actual.is_file() or actual.resolve() != actual:
                changed.append(actual.name + " missing")
                continue
            value = actual.read_bytes()
            if normalized(actual, original, os.fsencode(stock)) != normalized(actual, value, b"/src/out"):
                moves = (moved_diagnostics(original, value, source, layer)
                         if actual.name == "api_lint_report.txt" else None)
                if moves is None:
                    changed.append(actual.name)
                else:
                    print(kind, moves, "existing diagnostics moved with matching source")
            for suffix, label in (("_api", "current"), ("_removed", "removed")):
                if actual.name == edge.module + suffix + ".txt":
                    baseline = source / "frameworks/base/core/api" / (prefix + label + ".txt")
                    check(baseline.read_bytes() == original, "original API disagrees with source")
        differences += len(changed)
        print(kind, len(edge.outputs) - len(changed), "of", len(edge.outputs), "matching outputs",
              ", ".join(changed))
    return differences


def main():
    parser = ArgumentParser(description=__doc__, allow_abbrev=False)
    for arg in ("source", "preview", "xml", "stock_out", "graph_out", "scratch"):
        parser.add_argument(arg, type=graph.path)
    parser.add_argument("--run", action="store_true", help="run only the validated API checks")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--joint", type=graph.path, metavar="BUILD", help="check a disabled sdk-joint build")
    group.add_argument("--standalone", action="store_true", help="check the companion-only profile")
    group.add_argument("--restricted", action="store_true", help="check the restricted internal profile")
    group.add_argument("--internal", action="store_true", help="keep candidate hooks internal")
    group.add_argument("--control", action="store_true", help="rebuild the frozen baseline")
    a = parser.parse_args()
    os.umask(0o077)
    surfaces = preflight(a)
    print("Verified all API graphs and tool pins", flush=True)
    if not a.run:
        return
    work = Path(mkdtemp(prefix="control-" if a.control else "preview-", dir=a.scratch))
    print("Private child under scratch:", work.name, flush=True)
    prepare(work, a.stock_out, surfaces)
    layer = "control" if a.control else a.preview / "tree"
    profile = selection(a)
    if profile:
        layer = profile.materialize(a.source, a.preview, work / "narrow")
    command = [
        "/usr/bin/unshare", "--user", "--map-root-user", "--mount", "--net",
        "--propagation", "private", "/usr/bin/bash", "--noprofile", "--norc",
        HERE / "namespace.bash", work, a.source, layer,
        HERE / "inside.py",
    ]
    with (work / "api.log").open("xb") as log:
        status = subprocess.run(command, env=ENV, cwd=work, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT).returncode
    differences = compare(a.stock_out, work, a.source, surfaces, None if a.control else layer)
    check(status == 0 and differences == 0, "inspect private api.log and differing outputs")
    print("API replay completed")


if __name__ == "__main__":
    main()
