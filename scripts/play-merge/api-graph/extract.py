"""Read the pinned tiro non-updatable API graph as data, without running Ninja."""
from dataclasses import dataclass
from hashlib import sha1, sha256
import mmap
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from tiro_graph_pins import JOINT, PINS, SOURCE, STANDALONE, STOCK
sys.path.insert(0, str(HERE.parent))
import preview as preview_check

PROFILES = {"public": 4, "system": 9, "module-lib": 7, "test": 9}
BIN = "out/host/linux-x86/bin/"
NAME = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_.+/-]*")


@dataclass(frozen=True)
class Surface:
    module: str
    manifest: Path
    rsp: tuple[str, ...]
    aidl_flags: tuple[str, ...]
    aidl_groups: tuple[tuple[str, ...], ...]
    generated: tuple[str, ...]
    outputs: tuple[str, ...]
    dependencies: tuple[str, ...]


def check(ok, why):
    if not ok:
        raise ValueError(why)


def safe(path):
    check(NAME.fullmatch(path) and all(p not in ("", ".", "..") for p in path.split("/")),
          "unsafe or unsupported graph path")
    return path


def regular(root, relative):
    p = root / safe(relative)
    check(p.resolve(strict=True) == p and p.is_file(), "missing or linked input " + relative)
    return p


def fragment(out, profile, rule):
    # This product uses deterministic Soong shards. Reject a layout change.
    name = f"soong/build.lineage_tiro.{PROFILES[profile]}.ninja"
    master = regular(out, "soong/build.lineage_tiro.ninja")
    with master.open("rb") as f:
        check(any(l == f"subninja out/{name}\n".encode() for l in f), "unlinked fragment")
    with regular(out, name).open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        start = data.find(f"\nrule {rule}.aidl_0\n".encode())
        end = data.find(f"\n        {rule}.metalava_exportable $".encode(), start)
        check(0 < start < end < start + 16 * 1024**2, "unexpected module boundaries")
        block = data[start + 1:end]
    return block


def one(items, message):
    choices = list(items)
    check(len(choices) == 1, message)
    return choices[0]


def parse(out, profile, stock=False, *, standalone=False, joint=False):
    check(sum((stock, standalone, joint)) <= 1, "conflicting graph profiles")
    module = ("" if profile == "public" else profile + "-") + "api-stubs-docs-non-updatable"
    rule = f"m.{module}_android_common"
    base = f"out/soong/.intermediates/frameworks/base/api/{module}/android_common"
    manifest = base + "/metalava.sbox.textproto"
    block = fragment(out, profile, rule)
    if joint:
        block_pin, raw_pin = JOINT[profile]
    else:
        block_pin, raw_pin = STANDALONE[profile] if standalone else PINS[profile][int(stock)]
    check(sha256(block).hexdigest() == block_pin, "module block changed: " + module)
    parts = block.decode("ascii").replace("$\n", "").split("\n\n")
    builds = [p.splitlines()[0].split() for p in parts if p.startswith("build ")]
    raw = one((b for b in builds if b[1] == manifest + ":"), "missing manifest edge")
    check(len(raw) == 4 and raw[2] == "g.android.rawFileCopy", "unexpected manifest edge")
    check(re.fullmatch(r"out/soong/raw-lineage_tiro/([a-f0-9]{2})/\1[a-f0-9]{38}", raw[3]),
          "unexpected raw path")
    file = regular(out, raw[3][4:])
    data = file.read_bytes()
    check(sha1(data).hexdigest() == file.name, "raw manifest mismatch")
    check(sha256(data).hexdigest() == raw_pin, "unverified sbox input")
    check(data.count(f'file: "{base}/everything.metalava.rsp"'.encode()) == 1,
          "manifest response file mismatch")
    edge = one((b for b in builds if rule + ".metalava" in b), "missing metalava edge")
    idx = edge.index(rule + ".metalava")
    sep = edge.index("|", idx)
    outputs = tuple(safe(w.removesuffix(":")) for w in edge[1:idx] if w != "|")
    sources = tuple(map(safe, edge[idx + 1:sep]))
    deps = tuple(map(safe, edge[sep + 1:]))
    generated = tuple(w for w in sources + deps if w.startswith("out/") and w != manifest)
    check(manifest in deps and all(x.startswith(base + "/everything/") for x in outputs),
          "unexpected output layout")
    groups, flags = [], ()
    for part in parts:
        if not part.startswith("rule " + rule + ".aidl_"):
            continue
        aidl = rule + ".aidl_" + str(len(groups))
        check(part.startswith("rule " + aidl + "\n"), "shard order changed")
        fields = part.splitlines()[1].split(" && ")
        args = tuple(fields[2].removeprefix("FLAGS='").removesuffix("'").split())
        if not flags:
            flags = args
            check(flags.count("--min_sdk_version=10000") == 1, "unexpected AIDL min sdk")
            for flag in flags:
                check(flag == "--min_sdk_version=10000" or
                      (flag.startswith("-I") and safe(flag[2:])), "unrecognized AIDL flag")
        check(flags == args, "AIDL flags differ")
        b = one((b for b in builds if aidl in b), "missing shard")
        prefix = base + "/gen/aidl/"
        shard = prefix + "aidl" + str(len(groups))
        check(b[1:4] == [shard + ".srcjar:", aidl, "|"] and shard + ".srcjar" in deps,
              "unexpected shard edge")
        check(b[-3:] == [BIN + t for t in ("aidl", "dep_fixer", "soong_zip")], "AIDL tools")
        # Ninja edge input order differs from the invocation order within some batches.
        ordered = []
        for step in fields[3:-3]:
            tokens = step.split()
            check(len(tokens) == 5, "unexpected AIDL step")
            name = safe(tokens[3])
            check(name.endswith(".aidl") and tokens == [
                BIN + "aidl", "-d" + prefix + name + ".d", "$$FLAGS", name,
                shard + ".tmp/" + name[:-5] + ".java"], "unexpected AIDL input")
            ordered.append(name)
        check(sorted(ordered) == sorted(b[4:-3]), "AIDL input mismatch")
        groups.append(tuple(ordered))
    return Surface(module, file, sources, flags, tuple(groups), generated, outputs, deps)


def additions(before, after, source, tree, expected):
    added = set(after) - set(before)
    check(len(added) == expected and before == tuple(w for w in after if w not in added),
          "source delta or ordering changed")
    for name in added:
        check(not (source / name).exists(), "expected new source")
        regular(tree, name)


def compare(profile, before, after, stock_out, source, tree, *, standalone=False, joint=False):
    base = f"soong/.intermediates/frameworks/base/api/{after.module}/android_common"
    check(regular(stock_out, base + "/everything.metalava.rsp").read_bytes() ==
          " ".join(before.rsp).encode("ascii"), "stock response file mismatch")
    old = regular(stock_out, base + "/metalava.sbox.textproto").read_bytes()
    check(old == before.manifest.read_bytes(), "stock sbox mismatch")
    for key in ("outputs", "aidl_flags", "generated"):
        check(getattr(before, key) == getattr(after, key), profile + " changed " + key)
    cmd = re.compile(rb"^ command: .+$", re.M)
    check(len(cmd.findall(old)) == 1 and cmd.findall(old) == cmd.findall(after.manifest.read_bytes()),
          "Metalava commands differ")
    additions(before.rsp, after.rsp, source, tree, 23 if joint else 37)
    additions(sum(before.aidl_groups, ()), sum(after.aidl_groups, ()), source, tree, 8)
    additions(before.dependencies, after.dependencies, source, tree, 61 if joint else 75 if standalone else 76)
    if standalone or joint:
        core = "frameworks/base/core/java/com/android/internal/gmscompat/"
        check(core + "GmsCompatTrust.java" in after.dependencies and
              all(not name.endswith("GmsCompatLib.java") for name in after.dependencies),
              "unexpected companion trust dependencies")


def fingerprint_files(root, names, prefix):
    fingerprint = sha256()
    for name in sorted(names):
        check(name.startswith(prefix), "unexpected fingerprint prefix")
        fingerprint.update(name.encode() + b"\0")
        digest = sha256()
        with regular(root, name.removeprefix(prefix)).open("rb") as stream:
            while chunk := stream.read(1024**2):
                digest.update(chunk)
        fingerprint.update(digest.digest())
    return fingerprint.hexdigest()


def verify_generated(stock_out, names):
    check(fingerprint_files(stock_out, names, "out/") == STOCK, "stock generated inputs or outputs changed")


def load(graph_out, stock_out, source, preview, *, standalone=False, joint=False):
    """Read and validate four surfaces. Paths in tuples are source-root relative."""
    graph_out, stock_out, source, preview = (
        Path(p).resolve(strict=True) for p in (graph_out, stock_out, source, preview))
    tree = graph_out.parent / "narrow/tree" if standalone or joint else preview / "tree"
    preview_check.verify(source, preview)
    results = {}
    generated = set()
    original = set()
    for profile in PROFILES:
        before = parse(stock_out, profile, stock=True)
        after = parse(graph_out, profile, standalone=standalone, joint=joint)
        compare(profile, before, after, stock_out, source, tree, standalone=standalone, joint=joint)
        results[profile] = after
        generated.update(before.outputs + before.generated)
        original.update(before.rsp + before.dependencies + sum(before.aidl_groups, ()))
    inputs = {name for name in original if not name.startswith("out/")}
    check(fingerprint_files(source, inputs, "") == SOURCE, "stock source inputs changed")
    public = results["public"]
    for graph in results.values():
        check((graph.aidl_flags, graph.aidl_groups) == (public.aidl_flags, public.aidl_groups),
              "AIDL inputs differ across API surfaces")
    for flag in public.aidl_flags:
        if flag.startswith("-I"):
            root = source / flag[2:]
            check(root.resolve(strict=True) == root and root.is_dir(), "missing include")
    verify_generated(stock_out, generated)
    return results


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("Usage: extract.py GRAPH_OUT STOCK_OUT FROZEN PREVIEW")
    for label, item in load(*sys.argv[1:]).items():
        print(label, len(item.rsp), "response words,", len(item.aidl_groups), "AIDL groups,",
              len(item.generated), "generated references,", len(item.outputs), "outputs")
