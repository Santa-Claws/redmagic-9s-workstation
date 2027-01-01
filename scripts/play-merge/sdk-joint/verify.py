"""Check generated transaction sources, disabled entry points and class inventories."""
from hashlib import sha256
import re
from subprocess import run

from overlay import G, RETIRED, check, verify, replace
from wire import LOCAL, NAMES, OLD, compare
from policy import CHANGED, DESCRIPTOR

FRAMEWORK = "4d7622e7f02624a17b2c828441c5d5eebeee65ac7e0dc808aee252b8944154e1"
SERVER = "140cff03a105120bbcb868c7d5ac7e544a065a7ccf746162eae6462beb54853a"


def without_names(src):
    # Soong uses --transaction_names on framework-minus-apex. Match exactly
    # those two generated helpers and the corresponding maximum transaction ID.
    ids = re.findall(r"^    static final int TRANSACTION_(\w+) = "
                     r"\(android.os.IBinder.FIRST_CALL_TRANSACTION \+ (\d+)\);$", src, re.M)
    check(ids and [int(x) for _, x in ids] == list(range(len(ids))), "nonconsecutive transaction IDs")
    cases = "".join('        case TRANSACTION_' + key + ':\n        {\n          return "'
                    + key + '";\n        }\n' for key, _ in ids)
    names = """    /** @hide */
    public static java.lang.String getDefaultTransactionName(int transactionCode)
    {
      switch (transactionCode)
      {
""" + cases + """        default:
        {
          return null;
        }
      }
    }
    /** @hide */
    public java.lang.String getTransactionName(int transactionCode)
    {
      return this.getDefaultTransactionName(transactionCode);
    }
"""
    maximum = """    /** @hide */
    public int getMaxTransactionId()
    {
      return """ + ids[-1][1] + """;
    }
"""
    return replace(replace(src, names, ""), maximum, "")


def base_descriptor(src, name):
    if name not in CHANGED:
        return src
    original = 'DESCRIPTOR = "' + OLD + '.' + name + '";'
    return replace(src, original[:-2] + DESCRIPTOR + '";', original)


def contract(work, build):
    total = 0
    denied = 0
    for name in NAMES:
        src = (build / "gen" / G / (name + ".java")).read_text()
        twin = (work / "startup-app" / LOCAL / (name + ".java")).read_text()
        total += compare(base_descriptor(without_names(src), name), base_descriptor(twin, name), name)
        if name in CHANGED:
            bad = replace(twin, DESCRIPTOR, ".CapsV1")
            try:
                base_descriptor(bad, name)
            except ValueError:
                denied += 1
            else:
                raise ValueError("accepted old descriptor")
        if name != "IEmulatedSettingObserver":
            continue
        for before, after in [('return "changed";', 'return "other";'), ("return 0;", "return 1;"),
                              ("data.enforceNoDataAvail();", ""), ("writeInt(ownerUid)", "writeInt(0)"),
                              ("IBinder.FLAG_ONEWAY", "0"), ("FIRST_CALL_TRANSACTION + 0", "FIRST_CALL_TRANSACTION + 1")]:
            bad = replace(src, before, after)
            try:
                compare(without_names(bad), twin, name)
            except ValueError:
                denied += 1
                continue
            raise ValueError("accepted Binder drift")
    check(total == 32 and len(NAMES) == 5, "wrong transaction count")
    check(denied == 8, "missing transaction controls")
    print("5 interfaces, 32 transactions matched. 8 mutations refused.")


def method(text, selector):
    headers = [block for block in text.split("\n\n") if selector in block.split("\n    Code:", 1)[0]]
    check(len(headers) == 1, "ambiguous bytecode selector " + selector)
    return headers[0].split("\n    Code:", 1)[1]


def opcodes(code):
    return re.findall(r"^ +\d+: (\w+)", code, re.M)


def bytecode(frozen, build):
    javap = frozen / "prebuilts/jdk/jdk21/linux-x86/bin/javap"
    check(sha256(javap.read_bytes()).hexdigest() ==
          "1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf", "javap")
    roots = [G + "/GmsCompatApp", G + "/GmsHooks", "android/app/compat/gms/GmsCompat",
             "android/content/ContentResolver"]
    output = run([javap, "-c", "-p", *[build / "classes" / (name + ".class") for name in roots]],
                 cwd=build, stdout=-1, check=True, text=True, timeout=45,
                 env=dict(PATH="/usr/bin:/bin", LC_ALL="C", HOME=str(build), TMPDIR=str(build))).stdout
    app, hooks, gms, resolver = output.split('Compiled from "')[1:]
    check("static {};" not in app and "putstatic" not in app and "putfield" not in app
          and "System.exit" not in app and "linkToDeath" not in app, "transport side effects")
    for code, guards in [(app, ("connect", "iGms2Gca", "iClientOfGmsCore2Gca", "callRpcProvider",
                               "callFailed", "getString", "putString", "setProperties")),
                         (hooks, ("init", "setConfig"))]:
        for guard in guards:
            body = method(code, " " + guard + "(")
            check(opcodes(body) == ["invokestatic", "athrow"] and
                  "unavailable:()Ljava/lang/SecurityException;" in body, "active path " + guard)
    for code, selector, expected in [
        (hooks, " maybeOverrideBinder(", ["aconst_null", "areturn"]),
        (app, " registerObserver(", ["iconst_0", "ireturn"]),
        (app, " unregisterObserver(", ["return"]),
        (gms, " maybeEnable(", ["return"]),
        (gms, " canBeEnabledFor(", ["iconst_0", "ireturn"]),
        (gms, " isEnabledFor(int,", ["iconst_0", "ireturn"]),
        (gms, " isEnabledFor(java.lang.String, int, boolean)", ["iconst_0", "ireturn"]),
    ]:
        check(opcodes(method(code, selector)) == expected, "activation " + selector)
    check(re.findall(r"putstatic .*// Field (\w+)", gms) == ["cachedIsClientOfGmsCore"],
          "unexpected flag write")
    unregister = method(resolver, " unregisterContentObserver(")
    check(re.search(r"GmsCompat\.isEnabled:\(\)Z\n +\d+: ifeq +(\d+)\n +\d+: aload_1\n"
                    r" +\d+: invokestatic .*GmsCompatApp\.unregisterObserver:.*\n +\1: aload_1\n"
                    r" +\d+: invokevirtual .*ContentObserver\.releaseContentObserver:", unregister)
          and "IContentService.unregisterContentObserver:" in unregister, "ordinary unregister changed")
    print("Disabled transport, activation and ordinary observer cleanup checked in bytecode.")


def examine(frozen, work, build):
    contract(work, build)
    bytecode(frozen, build)
    classes = verify(build / "classes", 880, FRAMEWORK)
    services = verify(build / "server", 168, SERVER)
    forbidden = {x[:-5] for x in RETIRED if x.endswith(".java")}
    forbidden.update({"android/os/BinderDef", "android/os/HybridBinder", "android/os/BinderDefLoader",
                      "com/android/server/SystemServer"})
    check(not any(f[:-6].split("$", 1)[0] in forbidden for f in classes + services), "retired class")
