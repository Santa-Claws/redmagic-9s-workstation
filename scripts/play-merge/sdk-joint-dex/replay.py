"""Reproduce stock and candidate DEX streams for the two joint framework modules."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import mmap
import os
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / x) for x in ("hidden-check", "sdk-joint-hidden")]
import audit
from audit import check, regular
from probe import pinned
from runpy import run_path
sys.path.insert(0, str(HERE))
from references import compare
hidden = run_path(str(HERE.parent / "sdk-joint-hidden" / "check.py"))
examine = hidden["examine"]

BASE = "soong/.intermediates/frameworks/base/"
MAIN = BASE + "framework-minus-apex/android_common/"
LOCATION = BASE + "location/framework-location.impl/android_common/"
# module, jar, D8 input phase, input hash, reference dex jar, build edge, ordered libraries
TARGETS = [
    (MAIN, "framework.jar", "jarjar",
     "39e7c9da0e99f48a1dbf9596e431d6747e9530c76cd85d586ed8ffff1b8cf00e",
     "d8b940f00ad8292fe28d6f11438b59c350668559b5690b7f6fb25f33b8ab4427",
     "7e60f0c5d7c808d53eef59862a3dd6d24b3880260c376573aa3192d050975a02",
     "a63c55a67db6d59243f136069558bcef3db1f2472b39a1254c26ea9e08a2292b"),
    (LOCATION, "framework-location.jar", "package-check",
     "9005134ab56df0c105b1f4824772960919a8c7016920dd16c86a5a455ca7e314",
     "38281ad063cadb7266e9c240c4151858b8d2a96fe0a4d76793fd26c4b745c980",
     "646bc8ef9d5408fd9a114d555045d62e7260131dfddf8fd9cdb718bdd3b0269c",
     "506a702f1fcb841a5c3d6a21b92af4ed42a04a6d92adab7897eeb0c98bb18818"),
]


def block(out, shard, token, expected):
    with regular(out, f"soong/build.lineage_tiro.{shard}.ninja").open("rb") as src, \
            mmap.mmap(src.fileno(), 0, access=mmap.ACCESS_READ) as data:
        pos = data.find(token)
        check(pos > 0 and data.find(token, pos + 1) == -1, "missing or duplicate build edge")
        body = data[data.rfind(b"\n\n", 0, pos)+2:data.find(b"\n\n", pos)]
    if shard == 8:
        body = body.replace(b"$\n", b"")
    check(sha256(body).hexdigest() == expected, "changed build rule")
    return body.decode()


def execute(tmp, *cmd):
    result = run(cmd, cwd=tmp, timeout=420, stdout=-1, stderr=-1,
                 env=dict(PATH="/usr/bin:/bin", HOME=str(tmp), TMPDIR=str(tmp), LC_ALL="C.UTF-8"))
    if result.returncode or result.stdout or result.stderr:
        sys.stderr.buffer.write((result.stdout + result.stderr)[:2048])
        raise ValueError("tool failed or produced diagnostics")


def rebuild(tmp, out, frozen, java, target, *, main_count=855):
    module, name, phase, source_pin, dex_pin, edge_pin, library_pin = target
    source = pinned(out, module + phase + "/" + name, source_pin)
    reference = pinned(out, module + "dex/" + name, dex_pin)
    edge = block(out, 5, (module + "dex/" + name + ":").encode(), edge_pin)
    args = edge.split("    d8Flags = ")[1].splitlines()[0].split(" --lib ")
    check(args[0] == "-JDcom.android.tools.r8.enableListIterationRewriting=1 --min-api 36 --android-platform-build",
          "different D8 arguments")
    libs = [p.removeprefix("out/") for p in args[1:]]
    check(audit.aggregate(out, libs) == library_pin, "different D8 library inputs")
    d8 = pinned(out, "host/linux-x86/framework/d8.jar",
                "a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc")

    def compile_dex(kind, jar):
        dest = tmp / (kind + name.removesuffix(".jar"))
        dest.mkdir()
        execute(tmp, *java, "-Xmx4096M", "-XX:+TieredCompilation", "-XX:TieredStopAtLevel=1",
                "-Dcom.android.tools.r8.emitRecordAnnotationsInDex",
                "-Dcom.android.tools.r8.emitPermittedSubclassesAnnotationsInDex",
                "-XX:CICompilerCount=6", "-XX:+UseDynamicNumberOfGCThreads",
                "-Dcom.android.tools.r8.enableListIterationRewriting=1",
                "-cp", d8, "com.android.tools.r8wrappers.D8Wrapper", "--min-api", "36",
                "--android-platform-build", *[a for p in libs for a in ("--lib", out / p)],
                "--output", dest, "--no-dex-input-jar", jar)
        return {p.name: p for p in dest.iterdir()}

    old = compile_dex("original-", source)
    with ZipFile(reference) as ref:
        check(old.keys() == {x for x in ref.namelist() if x.endswith(".dex")} and
              all(p.read_bytes() == ref.read(n) for n, p in old.items()), "stock DEX mismatch")
    print(name, len(old), "byte-identical stock DEX streams", flush=True)
    patch = tmp / ("patch-" + name)
    with ZipFile(tmp / "joint.jar") as joint, ZipFile(patch, "x") as subset:
        names = {x for x in joint.namelist() if x.startswith("android/location/") == (module == LOCATION)}
        check(len(names) == (main_count if module == MAIN else 25), "unexpected class split")
        for x in sorted(names):
            subset.writestr(x, joint.read(x))
    tool = pinned(out, "host/linux-x86/framework/jarjar.jar",
                  "e66d49ed38d39cb2f0ea74435b4d0250b79a807e68fb1d5960a37c5b3f1a6853")
    pin = ("2c4e5cf5370de3e9e53bd51860ae4584ea635e8a4d178505a25287768edc9da1" if module == MAIN else
           "4d0ca462454e0f5e95f7e56f07e7f8c09820e856fa96f8b6c1b7525f1046446a")
    stages = [pinned(out, module + "repackaged-jarjar/repackaging.txt", pin)]
    if module == MAIN:
        stages.append(pinned(frozen, "frameworks/base/framework-jarjar-rules.txt",
                             "f8be63fcaaef0c0677f9121443a942fd6b1509edbe61a71601dbdeae3f5e36b1"))
    for i, rules in enumerate(stages):
        relocated = tmp / (str(i) + name)
        execute(tmp, *java, "-DremoveAndroidCompatAnnotations=true", "-jar", tool,
                "process", rules, patch, relocated, "1", "0")
        patch = relocated

    def family(x):
        return x[:-6].partition("$")[0]

    families = {family(x) for x in names}
    merged = tmp / ("input-" + name)
    with ZipFile(source) as src, ZipFile(patch) as fresh, \
            ZipFile(merged, "x", compression=ZIP_DEFLATED, compresslevel=1) as dst:
        check(set(fresh.namelist()) == names and len(fresh.namelist()) == len(names), "unexpected remap")
        replaced = {x for x in src.namelist() if x.endswith(".class") and family(x) in families}
        check(len(replaced) == (750 if module == MAIN else 24) and replaced <= names, "missing sibling")
        for x in src.namelist():
            if x not in replaced:
                dst.writestr(x, src.read(x))
        for x in sorted(names):
            dst.writestr(x, fresh.read(x))
    current = compile_dex("changed-", merged)
    check(current.keys() == old.keys(), "DEX count changed")
    raw = tmp / ("raw-" + name)
    with ZipFile(raw, "x") as bundle:
        for x, file in sorted(current.items()):
            bundle.write(file, x)
    align = pinned(out, "host/linux-x86/bin/zipalign",
                   "5bd0a7ac65cb4901058d9aaa49e88b905010338964c4e2ae00afdb39e5d8f2f8")
    execute(tmp, align, "4", raw, tmp / name)
    return "out/" + module + "aligned/" + name, tmp / name


def policy(tmp, out, frozen, replacements):
    # Only use the first tool invocation of each reviewed edge. Never invoke Ninja or a shell.
    rules = [block(out, 8, token, pin).partition("command = ")[2].partition(" &&")[0].split()
             for token, pin in list(audit.BLOCKS.items())[:2]]
    stubs, flags = rules
    files = {w.partition("=")[2][4:] for w in stubs if "=out/" in w and not w.endswith(".tmp")}
    files.update(w[4:] for w in flags if w.startswith("out/") and not w.endswith(".tmp"))
    check(audit.aggregate(out, sorted(files)) ==
          "4dd0715a6796348427e8c0e16a12c676651f43eca6b93a4d2ec4e6ac4c2e7ac7", "changed boot inputs")
    check(all(stubs.count("--boot-dex=" + name) == 1 for name in replacements), "missing boot module")
    tool = pinned(out, "host/linux-x86/bin/hiddenapi",
                  "37b757b83118788f5e836d821b19cebc750fd063d47b37b92550cc2bc837e797")
    inputs = [w.partition("=") for w in stubs[2:-1] if "=" in w]
    execute(tmp, tool, "list", "--fragment",
            *[key + "=" + str(replacements.get(value, out / value[4:])) for key, _, value in inputs],
            "--out-api-flags=" + str(tmp / "stubs"))
    override = {"out/soong/hiddenapi/hiddenapi-stub-flags.txt": tmp / "stubs",
                "out/soong/hiddenapi/hiddenapi-flags.csv.tmp": tmp / "flags"}

    def resolve(word):
        if word in override:
            return override[word]
        if word.startswith("out/"):
            return regular(out, word[4:])
        if word.endswith(".txt"):
            return regular(frozen, word)
        return word

    execute(tmp, *map(resolve, flags))


def main():
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "build", "scratch"):
        cli.add_argument(name, type=Path)
    frozen, out, build, scratch = [p.resolve(strict=True) for p in vars(cli.parse_args()).values()]
    check(scratch.stat().st_uid == os.getuid() and not scratch.stat().st_mode & 0o077
          and all(not scratch.is_relative_to(p) for p in (frozen, out, build, HERE.parents[2])),
          "choose private scratch outside the inputs and checkout")
    java = pinned(frozen / "prebuilts/jdk/jdk21/linux-x86/bin", "java",
                  "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    with TemporaryDirectory(dir=scratch, prefix="joint-dex-") as directory:
        tmp = Path(directory)
        examine(frozen, out, build, tmp)
        opts = [java, "-XX:-UsePerfData", "-XX:ActiveProcessorCount=4", "-Djava.io.tmpdir=" + directory]
        replacements = dict(rebuild(tmp, out, frozen, opts, target) for target in TARGETS)
        policy(tmp, out, frozen, replacements)
        report(tmp, out, replacements)


JOINT_REPLAY_FLAGS = "225ab0eae3425cf0b98f53f04c70518857dfdf4166fc01c418d776115ce09484"


def report(tmp, out, replacements, *, expected_flags=JOINT_REPLAY_FLAGS):
    def rows(path):
        data = {}
        with path.open() as stream:
            for line in stream:
                key, sep, flags = line.strip().partition(",")
                check(key not in data and sep and flags, "bad or duplicate flag row")
                data[key] = flags
        return data

    stock = rows(out / audit.FLAGS)
    new = rows(tmp / "flags")
    with ZipFile(tmp / "joint.jar") as joint:
        roots = {"L" + n[:-6].partition("$")[0] for n in joint.namelist()}

    def scoped(name):
        return name.partition(";")[0].partition("$")[0] in roots

    synthetic = {n for n in stock if scoped(n) and "$$ExternalSynthetic" in n.partition(";")[0]}
    check(len(synthetic) == 596 and sum(stock[n] == "blocked" for n in synthetic) == 460,
          "unexpected DEX scope")
    old_ctor = "Landroid/app/ActivityManager$$ExternalSyntheticLambda2;-><init>()V"
    new_ctor = old_ctor[:-2] + "Landroid/app/ActivityManager;)V"
    check(stock.keys() - new.keys() == {old_ctor} and old_ctor in synthetic
          and stock[old_ctor] == new[new_ctor] == "blocked" and new_ctor not in stock,
          "unexpected DEX loss")
    check(all(new[n] == stock[n] for n in stock if n != old_ctor), "stock flags changed")
    extra = new.keys() - stock.keys()
    check(all(scoped(n) for n in extra), "unexpected change outside scope")
    print("595/596 external synthetic entries retained, including all 136 nonblocked.")
    print("One blocked constructor replaced:", old_ctor, "=>", new_ctor)
    print(len(stock), "to", len(new), "boot members, no retained flags changed.")
    print("Additional flags", dict(Counter(new[n] for n in extra)))
    boot, _ = audit.graph(out)
    compare({n: out / n[4:] for n in boot}, replacements, stock, new)
    check(audit.digest(tmp / "flags") == expected_flags, "candidate flags changed")


if __name__ == "__main__":
    main()
