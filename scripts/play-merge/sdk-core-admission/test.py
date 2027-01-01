# SPDX-License-Identifier: Apache-2.0
"""Offline, scratch-only receipt and provider generation comparison."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PROVIDER = HERE.parent / "sdk-core-provider"
RECEIPT = HERE.parent / "services-early/receipt"
if sha256((PROVIDER / "test.py").read_bytes()).hexdigest() != "aa09ae348b5b8696d1efa281e489c896034de2ac18f7584d514a2b14f824332e":
    raise SystemExit("review provider test drift")
provider = runpy.run_path(str(PROVIDER / "test.py"))
verify, once, require = (provider[k] for k in ("verify", "once", "require"))


def lookup(frozen):
    path = frozen / "frameworks/base/services/core/java/com/android/server/pm/ComputerEngine.java"
    src = verify(path, "b6c8a328ed9e40683a92e0641de9961d3080307000ab9475db12cffc843b8147").read_text()

    def method(signature):
        require(src.count(signature) == 1, "changed ComputerEngine")
        i = src.index(signature)
        return src[i:src.index("\n    }", i) + 6]

    get = method("    public ProviderInfo getProviderInfo(")
    require(get.count("PackageInfoUtils.") == 2, "changed provider generation")
    methods = [once(method("    private long updateFlags("), "final UserManagerInternal", "final Lookup"),
               method("    public final long updateFlagsForComponent("),
               once(get, "ProviderInfo getProviderInfo(", "ProviderInfo original("),
               get.replace("PackageInfoUtils.", "PackageInfoTrial.")]
    return once((HERE / "Lookup.java.in").read_text(), "@METHODS@", "\n\n".join(methods))


def sources(frozen):
    def move(file, pin):
        return once(verify(RECEIPT / file, pin).read_text(), "package com.android.server.ext;",
                    "package com.android.server.pm.parsing;")

    receipt = move("OwnerReceipt.java", "3bcd15e6313cb8f5e6a9aa446c63176941874c7319b25412d461d3f6e4f9bc26")
    receipt = once(receipt, "compare(args, callingUid", "compare(args, pm, callingUid")
    receipt = once(receipt, "compare(Bundle args,", "compare(Bundle args, Computer pm,")
    anchor = "if (updated <= 0) return;"
    receipt = once(receipt, anchor, anchor + """
        if (!OwnerAdmission.consistent(pm, name, app, capture, packages.get(name), updated)) return;""")
    require(receipt.count("REVIEW = false;") == 1, "review must stay disabled")
    # Only this named host copy permits appending any receipt.
    trial = once(receipt.replace("OwnerReceipt", "TrialReceipt"), "REVIEW = false;", "REVIEW = true;")
    host = move("Host.java.in", "45e583a677586515e4a71df1cd262fe41a667b6d8eead09c616018ad6c24e0c8")
    host = once(host, "three Computer methods", "four Computer methods")
    host = once(host, "int[] seen)", "Lookup lookup, boolean trial)")
    host = once(host, "            seen[0]++;", "")
    host = once(host, "default ->", 'case "getProviderInfo" -> lookup.invoke(arguments);\n                default ->')
    call = "OwnerReceipt.append(args, pm, uid, requested, app);"
    host = once(host, call, """if (trial && TrialReceipt.REVIEW) TrialReceipt.append(args, pm, uid, requested, app);
        else if (OwnerReceipt.REVIEW) """ + call)
    # Reuse the exact projection predicate in the same temporary package.
    router = once((PROVIDER / "OwnerRouter.java").read_text(),
                  "private static boolean eligible(", "static boolean eligible(")
    return {"OwnerRouter": once(router, "REVIEW = false;", "REVIEW = true;"),
            "Lookup": lookup(frozen), "Host": host, "OwnerReceipt": receipt, "TrialReceipt": trial}


def compile_trial(frozen, stock, root, env, template, identity):
    for name, pin in (
        ("OwnerRouter.java", "65815882077d831b8a353a8a2c72160bf24dc29d950ac6cd757a56a00d8ec6b5"),
        ("Cases.java.in", "51ec166ea1b21f71af71c895815780c682c91d8a650e9ffcedbada1368599bcf"),
        ("Resolve.java.in", "8e4e4f6a5ffce4363d295a71a8f583f8bb2901de2bbaeea0e5462f80445dfe79"),
    ):
        verify(PROVIDER / name, pin)
    inputs = [HERE / "OwnerAdmission.java"]
    for name, text in sources(frozen).items():
        path = root / (name + ".java")
        path.write_text(text)
        inputs.append(path)
    template = provider["compile_trial"](frozen, stock, root, env, template, identity)
    base, out = stock / "soong/.intermediates", root / "compiled"
    system = base / "build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system"
    cp = str(out) + os.pathsep + provider["server"]["service_path"](stock, base)
    subprocess.run([frozen / "prebuilts/jdk/jdk21/linux-x86/bin/javac", "-proc:none", "--system",
                    system, "-sourcepath", "", "-cp", cp, "-J-Xmx768m", "-XDstringConcat=inline",
                    "-d", out, *inputs], cwd=root, env=env, check=True, timeout=90)
    template = once(template, "package android.app;", """package android.app;
import com.android.server.pm.parsing.Host;
import com.android.server.pm.parsing.Lookup;""")
    require(template.rstrip().endswith("\n}"), "changed fixture")
    return template.rstrip()[:-1] + (HERE / "Cases.java.in").read_text() + "}\n"


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 7:
        raise SystemExit("test.py FROZEN STOCK_OUT PREVIEW_TREE CATALOG HOST_INPUTS SCRATCH")
    provider["server"]["client"]["trial"](*(Path(v).resolve(strict=True) for v in sys.argv[1:]),
                                          server=compile_trial, companion=1011)
