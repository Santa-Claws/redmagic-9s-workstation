# SPDX-License-Identifier: Apache-2.0
"""Offline Android 16 provider scan and generated metadata checks. No APK code execution."""
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SERVER = HERE.parent / "sdk-bound-server"
server_path = SERVER / "test.py"
if sha256(server_path.read_bytes()).hexdigest() != "b6d135b93a1472c8b97ef3e83a8d0c3cc28f6bb155b428efb11722151b0e9ab0":
    raise SystemExit("Review the changed server fixture")
server = runpy.run_path(str(server_path))
require, verify = server["require"], server["verify"]


def once(text, old, new):
    require(text.count(old) == 1, "unexpected source shape")
    return text.replace(old, new)


def resolution(pm, projected):
    source = verify(pm / "resolution/ComponentResolver.java",
                    "c6b9c1c2275dbafe167b386e6ce251eb2f3ba322d1b2b215cf85d34fa6c44e14")
    base = verify(pm / "resolution/ComponentResolverBase.java",
                  "ca5073d3da3513d398858e54e6ac45de71014ece67deed98dbbdb3be3d70e681")

    def method(path, start):
        text = path.read_text()
        require(text.count(start) == 1, "unexpected resolver")
        first = text.index(start)
        return text[first:text.index("\n    }", first) + 6]

    ams = verify(pm.parent / "am/ActivityManagerService.java",
                 "9e555d20e0bb3c79f4f654204f53bcc6e70604f06a8028d2eaf260164ac363a6")
    methods = "\n\n".join((method(ams, "    boolean isSingleton("),
                           method(source, "    private void addProvidersLocked("),
                           method(base, "    public ProviderInfo queryProvider("),
                           method(base, "    public List<ProviderInfo> queryProviders(")))
    name = "TrialResolver" if projected else "StockResolver"
    if projected:
        require(methods.count("PackageInfoUtils.") == 5, "changed provider calls")
        methods = methods.replace("PackageInfoUtils.", "PackageInfoTrial.")
    return name, (HERE / "Resolve.java.in").read_text().replace("@METHODS@", methods).replace("@NAME@", name)


def flag_classes(base, out):
    # The host runtime and optimized guest omit these generated flag classes. Keep the ROM values.
    flag = "android.content.pm.flags-aconfig-java"
    jar = verify(base / "frameworks/base" / flag / "android_common/javac" / (flag + ".jar"),
                 "a7c729662165a723c371c786a19151266e24f7441c19ca422e9bbcdc2f30a307")
    with ZipFile(jar) as z:
        for cls in ("Flags", "FeatureFlags", "FeatureFlagsImpl"):
            path = "android/content/pm/" + cls + ".class"
            target = out / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as dst:
                dst.write(z.read(path))


def sources(write, identity, origin):
    identity_pm = write("OwnerSnapshot", once(identity.read_text(), "package android.app;",
                        "package com.android.server.pm.parsing;"))
    source = verify(SERVER / "OwnerPackages.java",
                    "a93aee2f4a90ef8cd1bac2088e7d7057a02b6107cd370af64c9eafa9248e9c27")
    packages = once(source.read_text(), "package com.android.server.am;", "package com.android.server.pm.parsing;")
    comparison = write("OwnerPackages", once(packages, "private boolean current(", "boolean current("))
    router = (HERE / "OwnerRouter.java").read_text()
    require(router.count("static final boolean REVIEW = false;") == 1, "review must stay off")
    end = "        assignFieldsComponentInfoParsedMainComponent(pi, p, pkgSetting, userId);\n"
    staged = once(origin.read_text(), end, end +
                  "        if (OwnerRouter.REVIEW) OwnerRouter.project(pkg, p, state, userId, pkgSetting, pi);\n")
    return staged, router, identity_pm, comparison


def compile_trial(frozen, stock, root, env, template, identity):
    base = stock / "soong/.intermediates"
    pm = frozen / "frameworks/base/services/core/java/com/android/server/pm"
    verify(pm / "ScanPackageUtils.java",
           "8cbcb8242cbeaabebde17b6811703a3903e42f238530bc386fefeba0af8840ba")
    origin = verify(pm / "parsing/PackageInfoUtils.java",
                    "e8deb7e998297b25cbb16b8ddd3c92021187a9e72cd6e24be2a8f8e67ed91f52")
    template = server["compile_trial"](frozen, stock, root, env, template, identity)
    out = root / "compiled"
    system = base / "build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system"
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    cp = str(out) + os.pathsep + server["service_path"](stock, base)

    def build(dest, *inputs):
        subprocess.run([jdk / "javac", "-proc:none", "--system", system, "-sourcepath", "", "-cp",
                        cp, "-J-Xmx1200m", "-XDstringConcat=inline", "-source", "21", "-target", "21",
                        "-d", dest, *inputs], env=env, cwd=root, check=True, timeout=120)

    def write(name, text):
        source = root / "provider" / (name + ".java")
        source.parent.mkdir(exist_ok=True)
        source.write_text(text)
        return source

    scan = write("ScanTrial", """package com.android.server.pm;
public final class ScanTrial {
    public static void ordinary(com.android.internal.pm.parsing.pkg.PackageImpl parsed) {
        ScanPackageUtils.applyPolicy(parsed, 0, null, false);
    }
    public static void override(PackageSetting state, String name, int mode) {
        boolean changed = switch (mode) {
            case 0 -> state.restoreComponentLPw(name, 0);
            case 1 -> state.enableComponentLPw(name, 0);
            case 2 -> state.disableComponentLPw(name, 0);
            default -> throw new AssertionError("unknown mode");
        };
        if (!changed) throw new AssertionError("expected a state change");
    }
}
""")
    build(out, scan)
    flag_classes(base, out)
    staged, router, identity_pm, comparison = sources(write, identity, origin)
    stock_path, disabled = root / "stock-pm", root / "off-pm"
    build(stock_path, origin)
    build(disabled, write("PackageInfoUtils", staged), identity_pm, comparison, HERE / "OwnerRouter.java")

    def code(dest, name):
        dump = subprocess.run([jdk / "javap", "-p", "-c", "-classpath", dest,
                               "com.android.server.pm.parsing." + name],
                              env=env, cwd=root, check=True, stdout=subprocess.PIPE, timeout=30).stdout
        # Ignore constant-pool slot numbers. Compare instruction offsets, descriptors and resolved refs.
        return re.sub(rb"(?m)^([ ]*\d+: \w+[ ]+)#\d+([^/\n]*?)[ ]+// ",
                      rb"\1#\2 // ", dump)

    before = code(stock_path, "PackageInfoUtils")
    require(b"OwnerRouter" not in before and before == code(disabled, "PackageInfoUtils"),
            "disabled provider path changed")
    # Distinct name so the Android 16 host test can call both implementations side by side.
    enabled = write("OwnerRouter", once(router, "REVIEW = false;", "REVIEW = true;"))
    trial = write("PackageInfoTrial", staged.replace("PackageInfoUtils", "PackageInfoTrial"))
    build(out, trial, enabled, identity_pm, comparison, write(*resolution(pm, False)),
          write(*resolution(pm, True)))
    require(code(out, "PackageInfoTrial").count(b"OwnerRouter.project:") == 1, "missing preview")
    print("PASS disabled PackageInfoUtils code, one preview at provider return")
    before = "            parsed.hideAsFinal();"
    template = once(template, "package android.app;", """package android.app;

import android.content.pm.ProviderInfo;
import com.android.server.pm.parsing.StockResolver;
import com.android.server.pm.parsing.TrialResolver;
import com.android.server.pm.parsing.PackageInfoTrial;""")
    template = once(template, before, "            com.android.server.pm.ScanTrial.ordinary(parsed);\n" + before)
    require(template.rstrip().endswith("\n}"), "unexpected host test")
    cases = (HERE / "Cases.java.in").read_text()
    if "private static final boolean MERGED = false;" in template:
        # Run the denial and retain base tests. The remaining methods target the merged process only.
        cases, delimiter, _ = cases.partition("    @Test public void afterScan()")
        require(delimiter and cases.count("@Test") == 1, "historical test mismatch")
    else:
        require("private static final boolean MERGED = true;" in template
                and cases.count("@Test") == 6, "provider cases changed")
    return template.rstrip()[:-1] + cases + "}\n"


if __name__ == "__main__":
    os.umask(0o077)
    args = sys.argv[1:]
    old = args[:1] == ["--historical"]
    if old:
        args = args[1:]
    if len(args) != 6:
        raise SystemExit("test.py [--historical] FROZEN STOCK_OUT PREVIEW_TREE CATALOG HOST_INPUTS SCRATCH")
    server["client"]["trial"](*(Path(v).resolve(strict=True) for v in args),
                              server=compile_trial, companion=1009 if old else 1011)
