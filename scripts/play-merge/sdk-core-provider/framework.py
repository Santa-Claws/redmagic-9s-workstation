# SPDX-License-Identifier: Apache-2.0
"""Rebuild the private services comparison with one shared identity and policy switch."""
from hashlib import sha256
import os
from pathlib import Path
import re
from runpy import run_path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
RECEIPT = HERE.parent / "services-early/receipt"
PM = "com/android/server/pm/parsing/"
EXT = "com/android/server/ext/PackageManagerHooks"
LOOKUP = PM + "PackageInfoUtils"
EXTRA = {PM + "Owner" + s for s in ("Receipt", "Router", "Packages", "Snapshot")}


def load(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("review " + path.name)
    return run_path(str(path))


receipt = load(RECEIPT / "framework.py", "633cd413d54161a77207f6b06b3d6153f81869fce7c2d1b2ca44c7f3d4a4d530")
trial = load(HERE / "test.py", "aa09ae348b5b8696d1efa281e489c896034de2ac18f7584d514a2b14f824332e")
check, pin, g, once = receipt["check"], receipt["pin"], receipt["g"], trial["once"]


def render(work, tree, frozen):
    check(tree == work / "redacted/tree" and tree.resolve() == tree, "use the private redacted tree")
    root = tree / g["source"]["SERVICE"]
    pm = root / PM
    pm.mkdir(parents=True, exist_ok=True)
    check(pm.resolve() == pm, "unexpected package path")
    original = pin(frozen / g["source"]["SERVICE"] / (LOOKUP + ".java"),
                   "e8deb7e998297b25cbb16b8ddd3c92021187a9e72cd6e24be2a8f8e67ed91f52")
    pin(HERE / "OwnerRouter.java", "65815882077d831b8a353a8a2c72160bf24dc29d950ac6cd757a56a00d8ec6b5")

    def write(name, text):
        target = pm / (name + ".java")
        with target.open("x") as dst:
            dst.write(text)
        return target

    staged, router, _, _ = trial["sources"](write, work / "test/identity/OwnerSnapshot.java", original)
    # Keep source positions of unrelated nested classes unchanged in both compiles.
    staged = once(staged, ";\n        if (OwnerRouter.REVIEW)", "; if (OwnerRouter.REVIEW)")
    write("PackageInfoUtils", staged)
    toggle = write("OwnerRouter", router)
    helper = pin(RECEIPT / "OwnerReceipt.java",
                 "3bcd15e6313cb8f5e6a9aa446c63176941874c7319b25412d461d3f6e4f9bc26").read_text()
    package = PM[:-1].replace("/", ".")
    for old, new in (
        ("package com.android.server.ext;", "package " + package + ";"),
        ("final class OwnerReceipt", "public final class OwnerReceipt"),
        ("static final boolean REVIEW = false;", "public static final boolean REVIEW = OwnerRouter.REVIEW;"),
        ("static void append(", "public static void append("),
    ):
        helper = once(helper, old, new)
    write("OwnerReceipt", helper)
    hook = root / (EXT + ".java")
    check(hook.resolve() == hook and hook.stat().st_nlink == 1, "require isolated hook copy")
    source = (work / "pm" / hook.name).read_text()
    check(source.count("OwnerReceipt.") == 2, "hook mismatch")
    hook.write_text(source.replace("OwnerReceipt.", package + ".OwnerReceipt."))
    return toggle


def inventory(path):
    folder = path / "classes"
    return {p.relative_to(folder).as_posix()[:-6]: sha256(p.read_bytes()).digest()
            for p in folder.rglob("*.class")}


def compare(before, after, enabled, disassemble, additions=frozenset()):
    baseline, candidate = inventory(before), inventory(after)
    check(len(baseline) == 7200 and not baseline.keys() - candidate.keys(), "baseline class set")
    extra = candidate.keys() - baseline.keys()
    changed = {k for k in baseline if candidate[k] != baseline[k]}
    expected = EXTRA | additions
    check(extra == expected and changed == {EXT, LOOKUP},
          f"unexpected class changes {sorted(extra ^ expected)} {sorted(changed ^ {EXT, LOOKUP})}")
    for name, call, prefix in (
        (EXT, "OwnerReceipt.append:", "Bundle.putIntArray:"),
        (LOOKUP, "OwnerRouter.project:", "assignFieldsComponentInfoParsedMainComponent:"),
    ):
        control = disassemble(before, name)
        result = disassemble(after, name)
        if not enabled:
            # javac may retain the class literal of a folded constant in the pool.
            # Match the full instruction stream and resolved comments, including all jump targets.
            def normalized(text):
                return re.sub(r"#\d+((?:, +\d+)?) +// ", r"#\1 // ", text)
            check(normalized(control) == normalized(result) and "OwnerReceipt" not in result
                  and "OwnerRouter" not in result, "disabled implementation drift " + name)
        else:
            check(call not in control and result.count(call) == 1, "unexpected hook count " + name)
            segment = next(chunk for chunk in result.split("\n\n") if call in chunk)
            check(segment.count(prefix) == 1 and segment.index(prefix) < segment.index(call),
                  "signature or hook order " + name)
    print(after.name, len(candidate), "classes, only two existing classes differ.",
          "Probe order verified." if enabled else "Disabled disassembly matches.")


class Extension(receipt["Startup"]):
    additions = frozenset()

    def prepare(self, work, tree, frozen):
        return render(work, tree, frozen)

    def inspect(self, dst, disassemble):
        pass

    def validate(self, work, frozen, out, tree, env, javac, javap, off, active):
        super().validate(work, frozen, out, tree, env, javac, javap, off, active)
        baseline = work / "server"
        toggle = self.prepare(work, tree, frozen)
        _, cp, system, *other = g["inputs"](frozen, out)
        cp[3:5] = [baseline / "framework.jar", baseline / "framework-repack.jar"]

        def disassemble(folder, name):
            return subprocess.check_output([javap, "-p", "-c", "-classpath", folder / "classes",
                                            name.replace("/", ".")], cwd=work, env=env,
                                           stdin=subprocess.DEVNULL, text=True, timeout=30)

        for enabled in (False, True):
            if enabled:
                toggle.write_text(once(toggle.read_text(), "REVIEW = false;", "REVIEW = true;"))
            dst = work / ("router-active" if enabled else "router-off")
            dst.mkdir()
            g["compile_module"](frozen, out, tree, dst, env, javac.with_name("java"), cp,
                                system, *other, True)
            compare(baseline, dst, enabled, disassemble, self.additions)
            self.inspect(dst, disassemble)


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit("framework.py OWNER_LAB SERVICES_SOURCE_RUN JOINED SESSION_SRC DELIVERY")
    os.umask(0o077)
    paths = [Path(v).resolve(strict=True) for v in sys.argv[1:]]
    receipt["base"]["main"](*paths, extension=Extension(paths[-1]))
