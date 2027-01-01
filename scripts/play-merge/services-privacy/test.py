# SPDX-License-Identifier: Apache-2.0
"""Exercise the derivative only in a new private workspace."""
from hashlib import file_digest
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stage as layer
from stage import CORE, HOOKS, check, digest


def files(root):
    result = {}
    for p in sorted(root.rglob("*")):
        check(not p.is_symlink(), "alias")
        if not p.is_dir():
            check(p.is_file(), "invalid file")
            result[str(p.relative_to(root))] = digest(p.read_bytes())
    return result


def fingerprint(root):
    return digest("".join(f"{k} {v}\n" for k, v in files(root).items()).encode())


def pin(path, expected):
    with path.open("rb") as f:
        check(file_digest(f, "sha256").hexdigest() == expected, "drift in " + path.name)
    return path


def compile_tree(lab, work, prior):
    frozen = lab / "frozen"
    base = (lab.parent / "sources/lineage-23.2/out/soong/.intermediates").resolve()
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    system = base / "libcore/core-all-system-modules/android_common/system"
    pin(system / "lib/modules", "e887a8f9a749744c35d1db23b8f06f73071a40da4550a48e1c4af7894bbbd81b")
    cp = [
        pin(base / "frameworks/base/framework-minus-apex/android_common/combined/framework.jar",
            "91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4"),
        pin(base / "frameworks/base/framework/android_common/turbine-combined/framework.jar",
            "85616c4dfa395a52199a7353a2f5f6e7a7111eee5d7643de0cd210ed5845cc28"),
        pin(base / "external/conscrypt/conscrypt/android_common_apex31/combined/conscrypt.jar",
            "5ec956bce0e88a42a6eb0b7939f3c850c4b9074b5470227488bc44c2cab0a0e0"),
        pin(frozen / "prebuilts/sdk/current/androidx/m2repository/androidx/annotation/annotation-jvm"
            / "1.11.0-alpha01/annotation-jvm-1.11.0-alpha01.jar",
            "0ede7cf06eb15210786f0dedd2a436906ec70f320749ccc12ffdbdfd342852b8"),
    ]
    for name, expected in (
            ("base", "b9e82f064676168e12b1b96965418c1dbb07dab8ec2218efff178ca9389269c0"),
            ("gen", "c8390bfef05358373dce89661cf91700314b5e51e8e50fa1cdc22df016d31ca6")):
        check(fingerprint(prior / name) == expected, "review precompiled inputs")
    src = sorted((work / "tree" / CORE).rglob("*.java"))
    generated = sorted((prior / "gen").rglob("*.java"))
    check((len(src), len(generated)) == (109, 11), "source count")
    classes = work / "classes"
    opts = dict(cwd=work, stdin=subprocess.DEVNULL, timeout=120,
                env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": str(work),
                     "TMPDIR": str(work)})
    subprocess.run([jdk / "javac", "-J-Xmx540m", "-J-XX:ActiveProcessorCount=2",
                    "-J-XX:-UsePerfData", "-J-Djava.io.tmpdir=" + str(work), "-proc:none", "-Xmaxwarns", "3",
                    "-XDstringConcat=inline", "-source", "17", "-target", "17", "--system", system,
                    "--patch-module", "java.base=" + str(prior / "base"), "-sourcepath", "",
                    "-cp", ":".join(map(str, cp)), "-d", classes, *src, *generated], check=True, **opts)
    check(len(files(classes)) == 836, "compiled class count changed")
    print("Compiled", len(src), "+", len(generated), "sources,", len(files(classes)), "classes")
    for prefix in HOOKS:
        for p in (classes / prefix).rglob("*.class"):
            code = p.read_bytes()
            for token in (b"toStringDeep", b"Generating serial", b"printStackTrace",
                          b"original value of "):
                check(token not in code, "unexpected diagnostic in " + p.name)
            if p.name.startswith("GmcDebug"):
                check(b"android/util/Log" not in code, "debug logging")
    code = subprocess.check_output([jdk / "javap", "-J-Xmx96m", "-J-XX:-UsePerfData",
                                    "-p", "-c", "-classpath", classes,
                                    "android.app.compat.gms.GmsCompat"], text=True, **opts)
    check(re.search(r"void maybeEnable\(android.content.Context\);\s+Code:\s+0: return\s*\n\n",
                    code), "startup no longer inert")
    for sig in (r"isEnabledFor\(int, java.lang.String, boolean\)", r"canBeEnabledFor\(java.lang.String\)"):
        check(re.search(sig + r";\s+Code:\s+0: iconst_0\s+1: ireturn\s*\n\n", code), "eligibility drift")
    check(not re.search(r"putstatic.*(isGmsCompatEnabled|isEligibleForClientCompat)", code),
          "eligibility flag write")


def regression(tree, tmp, frozen):
    original = files(tree)
    for path, lines in layer.ADJACENT.items():
        stock = frozen / CORE / path
        text = stock.read_text() if stock.is_file() else ""
        overlay = (tree / CORE / path).read_text().splitlines()
        for number in lines:
            check(overlay[number - 1].strip() not in text, "possible stock log overlap in " + path)
    work = tmp / "clean"
    layer.stage(tree, work)
    after = files(work / "tree")
    try:
        layer.stage(tree, work)
    except FileExistsError:
        check(files(work / "tree") == after, "existing destination changed")
    else:
        raise ValueError("overwrite permitted")
    changed = [name for name in original if after.get(name) != original[name]]
    check(original.keys() == after.keys() and all(
        name.startswith(CORE) and name.endswith(".java") for name in changed), "scope changed")
    print(len(changed), "modified Java files,", len(after) - len(changed), "unchanged sources")
    for name in after:
        text = (work / "tree" / name).read_text()
        check("GmsHooks.init(" not in text, "startup call added")
        if name.startswith(tuple(CORE + h for h in HOOKS)):
            for line in text.splitlines():
                if re.search(r"Log\.[devwi]\(", line):
                    check(layer.LITERAL.fullmatch(line), "nonliteral hook log")
            check("toStringDeep(" not in text and ".printStackTrace(" not in text, "payload retained")
    check(files(tree) == original, "original mutated")
    for case in ("enable", "payload", "alias", "missing"):
        copy = tmp / case
        shutil.copytree(tree, copy / "tree")
        shutil.copyfile(tree.parent / "inventory.json", copy / "inventory.json")
        core = copy / "tree" / CORE
        p = core / HOOKS[0] / "GmsHooks.java"
        if case == "enable":
            gate = core / HOOKS[1] / "GmsCompat.java"
            gate.write_text(gate.read_text().replace("// Disabled host profile.", "throw new Error();"))
        elif case == "payload":
            p.write_text(p.read_text().replace("Log.d(TAG,", "Log.v(TAG,"))
        else:
            p.unlink()
            if case == "alias":
                p.symlink_to(tree / p.relative_to(copy / "tree"))
        try:
            layer.stage(copy / "tree", tmp / "rejected")
        except ValueError:
            check(not (tmp / "rejected").exists(), "rejected output persisted")
        else:
            raise ValueError("negative accepted " + case)
        shutil.rmtree(copy)
    return work


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit("test.py OWNER_LAB SERVICES_SOURCE_TREE NO_LOCATION_BUILD PRIVATE_SCRATCH")
    lab, tree, prior, scratch = map(Path, sys.argv[1:])
    check(scratch.resolve(strict=True) == scratch and not scratch.stat().st_mode & 0o077
          and not any(scratch.is_relative_to(p) for p in (tree, prior, lab / "frozen")), "private scratch")
    with TemporaryDirectory(dir=scratch) as directory:
        compile_tree(lab, regression(tree, Path(directory), lab / "frozen"), prior)
    print("PASS static hook logs, disabled startup and four rejected inputs, overwrite refused")
