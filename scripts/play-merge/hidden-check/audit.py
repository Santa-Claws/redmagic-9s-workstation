"""Review pinned hidden API evidence without executing any graph commands."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
import mmap
from pathlib import Path
import re
import subprocess

ANNOTATIONS = ("soong/.intermediates/frameworks/base/boot/platform-bootclasspath/"
               "android_common/hiddenapi-monolithic/annotation-flags-from-classes.csv")
FLAGS = "soong/hiddenapi/hiddenapi-flags.csv"
REMOVED = "soong/.intermediates/frameworks/base/api/combined-removed-dex/android_common/gen/combined-removed-dex.txt"
STOCK = {
    ANNOTATIONS: "b76d846ad037c66206188842050ba0259b78866e4dda00afeebcd4971489ec22",
    FLAGS: "4c99912dd5c53b2e56683f26faf586e294f90cad7709ec787989d967b9e4751c",
    "soong/hiddenapi/hiddenapi-stub-flags.txt": "08da786b20e279a280ba588ca6924b87f442850aeb0d847ed3a2c63c1599f555",
    REMOVED: "4d4c8fe7bb1ec1edbbf2550bc8cebd704e6639ae397db2f940476cac845d593f",
}
# Inventory SHA-256, sorted member and annotation reports from class2nonsdklist.
REVISIONS = {
    "c6b35643955bee97144701af9eed992e5e5a66d100fc84d7f205d9ea54f75d8c": (
        4, "fe38555c15bf64a6907ac7430d35b31d7f860ff3a22cf10b7ed6e506d7ef04ea",
        "5508c085a040fb9442aeb8b8e166f231df3fadd02b4a2878328fb737606f8e4a"),
    "707bace429eec42e0dfede1a280bcc91b717a8bdc66e31dd96c21b65dd9d4a70": (
        5, "96816cdcf62f1b037c69815fef7b6977316fbefe6ca2ff3117d3d2e48eea54d7",
        "c9e791f56e11a0ed3b7352400de424ba3b999da14a0b58f0d6a680276a28dcd5"),
    "c96f17f10dad0caf4024caabbcec5e2e086bb3d0007c7bb341ff5f5e9b7e1152": (
        6, "6c4d3c9cd8aca1ddc620c724a353b6789b921fd8e0b441d207078f1ced7378d6",
        "babbe02b5c543648b54fe96559364d7f5282068e4797a1cdc659e0723be05c68"),
    "26906adb529a232dc1e91e89740198513fe85c0bba50c041ce13d1bbf5c5f46e": (
        7, "2ef6bc5b71a55f0603b04c078389619cec0c5f79168b9e259c10d6f4814189e2",
        "babbe02b5c543648b54fe96559364d7f5282068e4797a1cdc659e0723be05c68"),
}
RULE = b"rule m.platform-bootclasspath_android_common."
BLOCKS = {
    RULE + b"platform-bootclasspath-monolithic-hiddenapi-stub-flags": "f594638be6bbbe72483ee54a7ef9071576dec4bebe6b8fd9978848aff9675e21",
    RULE + b"hiddenAPIFlagsFile": "cc1c9401e7f8414bd76900c9d075a96f2f4f4ba61bccd23e09939df688415b5d",
    b"build out/soong/hiddenapi/hiddenapi-stub-flags.txt:": "ba545a18428b1b2dbe7461285e90c1cbd98a48fafd4a479d76f33d47a1e887dd",
    b"build out/soong/hiddenapi/hiddenapi-flags.csv:": "c684e0efa9b10bad9f2b220ee5d5155be5878b464b8333b88d28c9bbafe427e3",
    b"annotation-flags-from-classes.csv:": "9142faf52570108fba00cf2be0b16cad2b493ad369dc0e74e02b48424412feb5",
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def regular(root, name):
    p = root / name
    check(p.is_relative_to(root) and p.resolve(strict=True) == p and p.is_file(), "unsafe file " + name)
    return p


def digest(file):
    with file.open("rb") as stream:
        h = sha256()
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
        return h.hexdigest()


def inventory(frozen, preview):
    data = regular(preview, "inventory.json").read_bytes()
    pins = REVISIONS.get(sha256(data).hexdigest())
    check(pins, "unreviewed inventory")
    tree = preview / "tree"
    entries = json.loads(data)["entries"]
    paths = set()
    for name, before, after in entries:
        paths.add(name)
        if before is None:
            check(not (frozen / name).exists(), "expected added file")
        else:
            check(digest(regular(frozen, name)) == before, "stock changed " + name)
        check(digest(regular(tree, name)) == after, "preview changed " + name)
    check({str(p.relative_to(tree)) for p in tree.rglob("*") if p.is_symlink() or not p.is_dir()}
          == paths, "extra preview entries")
    return pins


def graph(root):
    shard = "soong/build.lineage_tiro.8.ninja"
    with regular(root, "soong/build.lineage_tiro.ninja").open("rb") as master:
        check(f"subninja out/{shard}\n".encode() in master, "unexpected graph layout")
    rules = []
    with regular(root, shard).open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        for token, pin in BLOCKS.items():
            pos = data.find(token)
            check(pos > 0 and data.find(token, pos + 1) == -1, "missing or ambiguous block")
            start = data.rfind(b"\n\n", 0, pos) + 2
            end = data.find(b"\n\n", pos)
            check(0 < start <= pos < end < start + 65536, "unexpected block boundaries")
            block = data[start:end].replace(b"$\n", b"")
            check(sha256(block).hexdigest() == pin, "graph block changed")
            rules.append(block.decode().split())
    boot = [w.removeprefix("--boot-dex=") for w in rules[0] if w.startswith("--boot-dex=")]
    lists = [w for w in rules[1] if w.endswith(".txt") and not w.startswith("out/")]
    check(len(boot) == 48 and len(lists) == 26, "graph inputs changed")
    return boot, lists


def aggregate(root, names, prefix=""):
    h = sha256()
    for name in sorted(names):
        check(name.startswith(prefix), "unexpected prefix")
        h.update(name.encode() + b"\0" + bytes.fromhex(digest(regular(root, name[len(prefix):]))))
    return h.hexdigest()


def baseline(out, frozen):
    boot, lists = graph(out)
    for path, pin in STOCK.items():
        check(digest(regular(out, path)) == pin, "stock data changed " + path)
    check(aggregate(frozen, lists) == "996544f8806223efd9b84af14846ef5cb7df2728478d81deb114ef1c165dfb46",
          "static hidden API lists changed")
    return boot, lists


def report(root, name, pin):
    lines = regular(root, name).read_bytes().splitlines(keepends=True)
    check(sha256(b"".join(sorted(lines))).hexdigest() == pin, "changed report " + name)
    return {row.decode().strip() for row in lines}


def compare(root, pins, out, frozen, lists):
    revision, members_pin, flags_pin = pins
    members = report(root, "members.txt", members_pin)
    flags = report(root, "flags.csv", flags_pin)
    owners = {s.split("->")[0] for s in members}

    def scoped(name):
        with regular(out, name).open() as stream:
            return {s.strip() for s in stream if s.partition("->")[0] in owners}

    annotations = scoped(ANNOTATIONS)
    stock = {row.partition(",")[0]: row.split(",")[1:] for row in scoped(FLAGS)}
    losses = {s for s in stock.keys() - members if "blocked" not in stock[s]}
    removed = annotations - flags
    added = flags - annotations
    check((len(removed), len(added), len(losses)) == ((1, 3, 1) if revision == 4 else (0, 0, 0)),
          "unexpected hidden API drift")
    print(len(owners), "owners,", len(members), "members,", len(annotations), "stock and",
          len(flags), "candidate annotations,", len(losses), "nonblocked losses")
    for name in sorted(removed):
        print("removed", name)
    for name in sorted(added):
        print("added", name)
    # Generated R and Manifest classes come from a host resource probe, not product resource linking.
    fresh = {s for s in members - stock.keys()
             if not re.match(r"L(android/(Manifest|R)|com/android/internal/R)[$;]", s)}
    packages = {s[1:].split(";->")[0].rsplit("/", 1)[0].replace("/", ".")
                for s in fresh}
    for path in [regular(frozen, name) for name in lists] + [regular(out, REMOVED)]:
        entries = set(path.read_text().splitlines())
        check(not entries.intersection(fresh) and not entries.intersection(stock.keys() - members)
              and not entries.intersection(packages), "static list overlap " + path.name)
    print("No new non-resource direct static list overlap or stock list member loss")
    return members


def veridex(frozen, out, boot, dex, dex_pin, result_pin):
    tool = regular(frozen, "prebuilts/module_sdk/art/current/host-exports/x86_64/bin/veridex")
    check(digest(tool) == "889ab10f6037f965adaf40c22e8d2521af33da0c44e5c5815e788a7bdaf7bcac", "veridex changed")
    check(digest(dex) == dex_pin, "DEX changed")
    check(aggregate(out, boot, "out/") == "f1a96ba710c6c7432d426f6dd43cbfa7d9a49a50e3a9e9db1c14f5f3ec0d7934",
          "boot DEX inputs changed")
    check(":" not in str(out) + str(dex), "path separators in dex inputs")
    stubs = ":".join(str(out / name[4:]) for name in boot)
    data = subprocess.run([tool, "--target-sdk-version=36", "--dex-file=" + str(dex),
                           "--core-stubs=" + stubs, "--api-flags=" + str(out / FLAGS)],
                          env={"PATH": "/usr/bin:/bin"}, capture_output=True, check=True).stdout
    check(sha256(data).hexdigest() == result_pin,
          "unexpected Veridex evidence")
    return data.decode()


def library(frozen, out, boot, dex, members, revision):
    if revision == 6:
        evidence = ("7c41096232be3262e109809288f987c411f06aabe0cb37b4b86c82118bf73fec",
                    "e360f1573affc07133838cef3f11d0c429c436baa65b0f5fb1c090bc3d0501bf")
        direct, sdk = 19, 175
    else:
        check(revision in (4, 5), "unknown library")
        direct, sdk = 20, 176
        evidence = ("8a0e72ac48281d7b83a7d6a97d4bf283148c094ae58b1711de5cde12140998db",
                    "cdff36211c9ebbd72df1bab365a8aae112f9624d62c31e0e7dd30f69e698c86d")
    data = veridex(frozen, out, boot, dex, *evidence)
    refs = re.findall(r"^#\d+: Linking (\S+) (\S+) use", data, re.M)
    counts = Counter(label.split(",")[0] for label, _ in refs)
    check(counts == dict(sdk=sdk, invalid=direct + 11, unsupported=4, blocked=12, **{"max-target-p": 1, "max-target-o": 2}),
          "changed link report")
    print("Stock Veridex links", dict(counts))
    for label, name in refs:
        if label.startswith(("blocked", "max-target-")):
            print(label, name)
    if members:
        matched = [name for label, name in refs if label == "invalid" and name in members]
        check(len(matched) == direct, "preview descriptor coverage changed")
        # Reviewed declaring types for this exact report, not general hierarchy resolution.
        parents = {
            "android/content/pm/ApplicationInfo": "android/content/pm/PackageItemInfo",
            "android/content/pm/ProviderInfo": "android/content/pm/PackageItemInfo",
            "android/os/Bundle": "android/os/BaseBundle",
            "java/lang/Exception": "java/lang/Throwable",
            "java/lang/LinkageError": "java/lang/Throwable",
            "java/util/function/UnaryOperator": "java/util/function/Function",
            "android/ext/settings/app/AswBlockPlayIntegrityApi": "android/ext/settings/app/AppSwitch",
        }
        inherited = []
        for label, name in refs:
            if label == "invalid" and name not in members:
                owner, desc = name[1:].split(";->")
                parent = parents[owner]
                if desc.startswith("applicationInfo:"):
                    parent = "android/content/pm/ComponentInfo"
                inherited.append(f"L{parent};->{desc}")
        with regular(out, FLAGS).open() as flags:
            public = {line.partition(",")[0] for line in flags if ",public-api," in line
                      and line.partition(",")[0] in inherited}
        check(len(inherited) == 11 and sum(s in public for s in inherited) == 9
              and sum(s in members and s not in public for s in inherited) == 2, "inherited descriptor mismatch")
        print("Stock invalid links", direct, "direct candidate, 2 inherited candidate, 9 inherited public")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("stock", type=Path)
    parser.add_argument("preview", type=Path)
    parser.add_argument("--graph-out", type=Path)
    parser.add_argument("--reports", type=Path)
    parser.add_argument("--dex", type=Path)
    args = parser.parse_args()
    frozen, out, preview = (p.resolve(strict=True) for p in (args.frozen, args.stock, args.preview))
    pins = inventory(frozen, preview)
    boot, lists = baseline(out, frozen)
    if args.graph_out:
        candidate = args.graph_out.resolve(strict=True)
        narrow = candidate.parent / "narrow"
        if pins[0] in (5, 6, 7):
            check(inventory(frozen, narrow) == pins, "wrong graph staging inventory")
        else:
            check(not narrow.exists(), "preview 4 predates graph narrowing")
        check(candidate != out and graph(candidate) == (boot, lists), "different or stock graph")
    print("Verified preview", pins[0], "stock flags and static lists. Candidate graph checked:", bool(args.graph_out))
    members = compare(args.reports.resolve(strict=True), pins, out, frozen, lists) if args.reports else None
    if args.dex:
        check(pins[0] != 7, "no client library in the standalone profile")
        library(frozen, out, boot, args.dex.resolve(strict=True), members, pins[0])
    print("Evidence check only. No runtime clearance.")


if __name__ == "__main__":
    main()
