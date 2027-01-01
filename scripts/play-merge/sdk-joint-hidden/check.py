"""Compare the exact joint host framework output against existing Lineage hidden API evidence."""
from argparse import ArgumentParser
from collections import Counter
import os
import re
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / d) for d in ("hidden-check", "sdk-joint")]
import audit
from audit import check, regular
from probe import CP, pinned
from overlay import FINAL, verify
from verify import FRAMEWORK, SERVER

# Sorted report digests for this joint build. Stock pins remain in hidden-check/audit.py.
REPORTS = ("joint", "cf0719ca36d5b29dd36b2c332c093a2562ac7f04606c76f80dfe4eef5d5ab97c",
           "babbe02b5c543648b54fe96559364d7f5282068e4797a1cdc659e0723be05c68")
PROVIDER = ("frameworks/base/packages/SettingsProvider/src/com/android/providers/settings/"
            "SettingsProvider.java")


def provider(frozen, build, members):
    stock = pinned(frozen, PROVIDER,
                   "d84044ff0d64af9654903258d3dfc706a26b704116ea47766b63b98dddaed979").read_text()
    check(not (build / "tree" / PROVIDER).exists(), "provider must stay stock")
    settings = "Landroid/provider/Settings"
    args = "Ljava/util/Set;Ljava/util/Set;Landroid/util/ArrayMap;"
    expected = {settings + ";->getPublicSettingsForClass(Ljava/lang/Class;" + args + ")V"}
    for k in ("System", "Secure", "Global"):
        expected.add(settings + "$" + k + ";->getPublicSettings(" + args + ")V")
        call = (f"Settings.{k}.getPublicSettings(sAll{k}Settings, sReadable{k}Settings,\n"
                f"                sReadable{k}SettingsWithMaxTargetSdk")
        check(stock.count(call + ");") == 1, "SettingsProvider call changed")
    check(expected <= members, "missing SettingsProvider descriptor")
    print("Three SettingsProvider targets and Settings private helper retained.")


def coverage(frozen, out, build, names, members, tmp):
    classes = {"L" + name[:-6] + ";" for name in names}
    owners = {m.partition("->")[0] for m in members}
    check(owners <= classes and len(classes - owners) == 163, "unexpected member ownership")
    # Also cover nested classes with no reported members and absent sibling classes.
    def root(owner):
        return owner.rstrip(";").partition("$")[0]

    roots = set(map(root, classes))
    jar = next(path for path in CP if path.endswith("/combined/framework.jar"))
    stock_jar = pinned(out / "soong/.intermediates", jar, CP[jar])
    with ZipFile(stock_jar) as stock:
        scoped = {"L" + n[:-6] + ";" for n in stock.namelist()
                  if n.endswith(".class") and root("L" + n[:-6]) in roots}
    check(len(scoped) == 750 and scoped <= classes, "missing stock JVM classes")
    with regular(out, audit.ANNOTATIONS).open() as stream:
        check(all(line.partition("->")[0] in owners for line in stream
                  if root(line.partition("->")[0]) in roots), "missing annotated owner")
    missing, generated = set(), Counter()
    with regular(out, audit.FLAGS).open() as stream:
        for line in stream:
            name, _, flags = line.strip().partition(",")
            owner, _, member = name.partition("->")
            if root(owner) not in roots or name in members:
                continue
            if owner not in classes:
                check("$$ExternalSynthetic" in owner, "unexpected missing DEX owner")
                generated["external_blocked" if flags == "blocked" else "external_other"] += 1
                continue
            check(flags == "blocked", "missing nonblocked stock member")
            if member.startswith(("-$$Nest$", "$r8$lambda$", "$record$")):
                generated[member.split("$", 2)[1] or "nest"] += 1
            elif member.startswith("<init>(") and "-IA;" in member:
                generated["constructor"] += 1
            else:
                missing.add(name)
    check(generated == dict(external_blocked=460, external_other=136, nest=295,
                            r8=66, record=9, constructor=55),
          "unexpected DEX synthetic patterns")
    print("750 scoped stock JVM classes retained. Stock DEX-only name patterns", dict(generated))
    check(not missing, "loss beyond known DEX name patterns")
    provider(frozen, build, members)
    transactions(frozen, stock_jar, tmp)


def transactions(frozen, stock, tmp):
    # -m reports field names and types, but misses changes in transaction numbers.
    javap = pinned(frozen / "prebuilts/jdk/jdk21/linux-x86/bin", "javap",
                   "1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf")
    stubs = ["android.app.IApplicationThread$Stub", "android.content.pm.IPackageManager$Stub",
             "android.content.pm.IPackageInstallerSession$Stub"]

    def ids(jar):
        raw = run([javap, "-J-XX:-UsePerfData", "-p", "-constants", "-classpath", jar, *stubs],
                  cwd=tmp, check=True, timeout=30, stdout=-1, text=True,
                  env=dict(PATH="/usr/bin:/bin", HOME=str(tmp), TMPDIR=str(tmp), LC_ALL="C")).stdout
        sets = []
        for stub in stubs:
            body = raw.split("public abstract class " + stub + " extends ")[1].split("\n}")[0]
            rows = re.findall(r"static final int TRANSACTION_(\w+) = (\d+);", body)
            check(rows and len(rows) == len(dict(rows)), "missing or duplicate transaction")
            sets.append(dict(rows))
        return sets

    original, joint = ids(stock), ids(tmp / "joint.jar")
    check(list(map(len, original)) == [66, 222, 34] and list(map(len, joint)) == [67, 229, 35],
          "unexpected AIDL method count")
    appended = [
        ["onGosPackageStateChanged"],
        ["getExtraAppBindArgs", "skipSpecialRuntimePermissionAutoGrantsForPackage",
         "getGosPackageState", "setGosPackageState", "findPackage", "updateListOfBusyPackages",
         "sendBootCompletedBroadcastToPackage"],
        ["getId"],
    ]
    for old, new, extra in zip(original, joint, appended, strict=True):
        check(old.items() <= new.items(), "changed stock transaction ID")
        expected = {k: str(i) for i, k in enumerate(extra, len(old) + 1)}
        check(new == old | expected, "unexpected appended transactions")
    print(sum(map(len, original)), "stock transaction IDs retained across three AIDL stubs.")


def examine(frozen, out, build, tmp):
    verify(build / "tree", 169, FINAL)
    verify(build / "server", 168, SERVER)
    names = verify(build / "classes", 880, FRAMEWORK)
    _, lists = audit.baseline(out, frozen)
    java = pinned(frozen / "prebuilts/jdk/jdk21/linux-x86/bin", "java",
                  "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    tool = pinned(out / "host/linux-x86/framework", "class2nonsdklist.jar",
                  "ddc655d44dfedd51f940d5d9ca6fa4bec11f99107cf59a504de3c733b96a7bbd")
    with ZipFile(tmp / "joint.jar", "x") as jar:
        for name in names:
            check(name.endswith(".class"), "unexpected input")
            jar.write(regular(build / "classes", name), name)
    cmd = [java, "-Xmx256m", "-XX:-UsePerfData", "-XX:ActiveProcessorCount=2",
           "-Djava.io.tmpdir=" + str(tmp), "-jar", tool]
    opts = dict(cwd=tmp, check=True, timeout=90,
                env=dict(PATH="/usr/bin:/bin", HOME=str(tmp), TMPDIR=str(tmp), LC_ALL="C.UTF-8"))
    with (tmp / "members.txt").open("xb") as stream:
        run([*cmd, "-m", "joint.jar"], stdout=stream, **opts)
    run([*cmd, "-s", out / "soong/hiddenapi/hiddenapi-stub-flags.txt",
         "-w", "flags.csv", "joint.jar"], **opts)
    members = audit.compare(tmp, REPORTS, out, frozen, lists)
    coverage(frozen, out, build, names, members, tmp)


if __name__ == "__main__":
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    for name in ("frozen", "stock", "build", "scratch"):
        cli.add_argument(name, type=Path)
    *inputs, scratch = [p.resolve(strict=True) for p in vars(cli.parse_args()).values()]
    check(scratch.stat().st_uid == os.getuid() and not scratch.stat().st_mode & 0o077
          and all(not scratch.is_relative_to(p) for p in inputs + [HERE.parents[2]]),
          "choose private scratch outside the inputs and checkout")
    with TemporaryDirectory(dir=scratch, prefix="joint-hidden-") as directory:
        examine(*inputs, Path(directory))
