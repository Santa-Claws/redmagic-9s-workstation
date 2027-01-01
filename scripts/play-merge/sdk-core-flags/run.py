"""Offline comparison of the dormant Core flag producers and a stock-compatible collector."""
from hashlib import sha256
import re
import os
from pathlib import Path
import runpy
from subprocess import run
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE / "sdk-foundation"))
import dictionary as v
from dictionary import check, require, replace

PKG = "com/android/internal/gmscompat/"
FLAGS = PKG + "flags/"
PRODUCERS = {
    "GmsFlagOverrides": "114085145b3489c73e7ab60df69a7814f1d584109e86bcfa22f4bd76eaa263cb",
    "GservicesFlags": "dd3bb70f6d4d6bac14a7cf712b2c6a2baacf174f075f410851bbc4e34bac0211",
    "PhenotypeFlags": "b13c277007671215ad0e425a41cb048c8a6746b737c408f0490ab7caa0d9560d",
}
ORIGINAL = {
    FLAGS + "GmsFlagOverrides$1": "15ec21d56ec68ebca5515df13f9adfdeb6fc543e8d95887360a071314adf32a3",
    FLAGS + "GmsFlagOverrides": "d059d0c3956f821dfbfba37fab98e59ce6cc9d929c73df1c474ebf79c408d7ae",
    FLAGS + "GservicesFlags": "d7d77573146da5eaf6bfc19be74ce849a685e4b92119752033f00e5bd70ae96b",
    FLAGS + "PhenotypeFlags": "f7a3797cc87d4fc9678207e79cf92c60b55b21b502d5c0c6558b60adf13df59f",
    "android/os/Bundle$1": "fb5d1e70b8200d4c35bd9593ccd59743cce12b8581cfe518aa309004902860b6",
    "android/os/Bundle$HasBinderStatus": "2fcd8490b6df0c7088f2b8786a4e12b4cc0598802f57e139529218eadc879c1c",
    "android/os/Bundle": "4212c12b9fd2deacceee8c49dca6a601cfae9c5b7ec6559781115a377a29d80c",
    "android/os/BaseBundle$NoImagePreloadHolder": "cef8717e125b740aa0025a8db0c60672ccf9b567843f97871c4aa334bffd44c7",
    "android/os/BaseBundle": "c1b3a96fd8327a49264ecde08c3e4509f8803fa44c6b052b397cd583111a1c61",
}


def collector(src, name):
    raw = require(src / FLAGS / (name + ".java"), PRODUCERS[name]).read_text()
    raw = replace(raw, "import android.app.compat.gms.GmsCompat;", "import java.util.List;")
    raw = replace(raw, "import android.ext.PackageId;", "import com.android.internal.gmscompat.flags.GmsFlag;")
    raw = replace(raw, "package com.android.internal.gmscompat.flags;", "package com.android.internal.gmscompat;")
    raw = replace(raw, "import android.util.Log;", "")
    raw = replace(raw, "public class " + name, "final class " + name)
    raw = replace(raw, "public static void applyOverrides(GmsCompatConfig config)",
                  "static void collect(GmsCompatConfig config, List<Intent> result)")
    raw = replace(raw, "PackageId.GMS_CORE_NAME", '"com.google.android.gms"')
    raw = raw[:raw.index("Log.d(")] + raw[raw.index("GmsCompat.appContext().sendBroadcast(intent);"):]
    return replace(raw, "GmsCompat.appContext().sendBroadcast(intent);", "result.add(intent);")


def compile_test(frozen, stock, build, caps, tmp):
    src = build / "tree/frameworks/base/core/java"
    replay = runpy.run_path(str(require(BASE / "sdk-projection/test.py",
                              "18625edb792aff6a2778f2c86f16af71a174ddb4e4e64994914475d16aacd8a8")))
    for label, items in (("donor", ORIGINAL), ("config", {PKG+k: v for k,v in replay["CLASSES"].items()})):
        for name, digest in items.items():
            rel = name + ".class"
            dest = tmp / label / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(require(build / "classes" / rel, digest).read_bytes())

    def write(name, code):
        path = tmp / (name + ".java")
        path.write_text(code)
        return path

    raw = require(src / "android/app/compat/gms/GmsCompat.java",
                  "deb6a9b13b86d2a845ce15344477503495eb139cba75b4bd9b0082e06a8c5e79").read_text()
    start = raw.index("    public static boolean hasPermission(@NonNull String perm) {")
    method = raw[start:raw.index("\n    }", start) + 6]
    compat = write("GmsCompat", """package android.app.compat.gms;
import android.annotation.NonNull;
import android.content.Context;
import android.content.pm.*;
import android.app.ActivityThread;
import android.os.RemoteException;
import com.android.internal.gmscompat.GmsHooks;
public final class GmsCompat {
    public static Context ctx;
    public static Context appContext() { return ctx; }
""" + method + "\n}")
    hooks = write("GmsHooks", """package com.android.internal.gmscompat;
public final class GmsHooks {
    static GmsCompatConfig config;
    public static GmsCompatConfig config() { return config; }
}""")
    log = write("Log", """package android.util;
public final class Log { public static int d(String tag, String message) {return 0;} }""")
    decoder = write("Caps", "package com.android.internal.gmscompat;\n" + caps)
    require(decoder, "a4b585d131d40ed7049f5c628b0908cdfeb616f3375de0e3c8a66955203db9ef")
    projection = require(BASE / "sdk-projection/Projection.java",
                         "6d9b1f8e93ea6b155039271c2d4eb3a5e86418eb32f66774835607de099cb5c0")
    fixture = replace((HERE / "Check.java.in").read_text(), "TOKEN", hex(v.TOKEN) + "L")
    test = write("Check", fixture)
    jar = require(stock / "soong/.intermediates/frameworks/base/framework-minus-apex/android_common/combined/framework.jar",
                  "91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4")
    sdk = require(frozen / "prebuilts/sdk/36/public/android.jar",
                  "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    opts = dict(cwd=tmp, timeout=90, check=True, env=dict(HOME=str(tmp), TMPDIR=str(tmp),
                PATH="/usr/bin:/bin", LC_ALL="C.UTF-8"))
    cc = [jdk / "javac", "-J-Xmx384m", "-proc:none", "-sourcepath", ""]
    cp = f"config:{jar}:{sdk}"
    run([*cc, "-cp", cp, "-d", "host", compat, hooks, decoder, projection], **opts)
    run([*cc, "-d", "donor", log], **opts)
    run([*cc, "-cp", "donor:host:" + cp, "-d", "donor-test", test], **opts)
    java = [jdk / "java", "-Xmx256m", "-cp"]
    run([*java, "donor-test:donor:host:" + cp, "com.android.internal.gmscompat.Check"], **opts)

    producers = [write(name, collector(src, name)) for name in ("GservicesFlags", "PhenotypeFlags")]
    run([*cc, "-cp", "host:" + cp, "-d", "candidate", HERE / "CoreFlagBatch.java", *producers], **opts)
    for file in (tmp / "candidate").rglob("*.class"):
        check(not any(term in file.read_bytes() for term in
                      (b"sendBroadcast", b"registerReceiver", b"android/util/Log", b"toStringDeep",
                       b"android/content/Context")), "collector acquired a side effect")
    start = fixture.index("        GmsFlagOverrides.init(this);")
    end = fixture.index("        System.out.println", start)
    test.write_text(fixture[:start] + """
        for (int i = -1; i < 64; i++) {
            try {
                CoreFlagBatch.collect(i < 0 ? 0 : WORD ^ (1L << i));
                throw new AssertionError();
            } catch (SecurityException expected) {
                check(checks == 0 && queue.isEmpty() && listener == null);
            }
        }
        for (int[] step : new int[][]{{0,33},{1,32},{3,30},{2,31},{0,33}}) {
            grants = step[0];
            var batch = CoreFlagBatch.collect(WORD);
            check(listener == null && queue.isEmpty());
            queue.addAll(batch);
            consume(step[1]);
        }
""" + fixture[end:])
    run([*cc, "-cp", "candidate:host:" + cp, "-d", "candidate-test", test], **opts)
    run([*java, "candidate-test:candidate:host:" + cp, "com.android.internal.gmscompat.Check"], **opts)
    print("PASS stock collector rejected 65 invalid words before permission reads, no broadcast or logging.")


def receivers(stock, catalog):
    tools = stock / "host/linux-x86/bin"
    aapt = require(tools / "aapt2", "b1780a9109c450912a75cd3b6ff7e8eac9cb02533bd771f0bdc43762c38e9811")
    require(tools / "apksigner", "b47549e373b895ce6ca620d0c7887e674d9615ffa837a86ac601dcfd04adb0f0")
    require(tools.parent / "framework/apksigner.jar", "3eddf6fcaf31c0fcbfab9998cbf75962becd8bc480ea433a0d740a02b20684a7")
    require(BASE / "play-index.py", "27f93f6980dd8e557dc418a2cc27045c0f4984393471865a1b1eb0558698bba1")
    verifier = runpy.run_path(str(require(BASE / "play-apks.py",
                            "fcc9d3e862f79f8eff5f79605be1a65ff0ebf2466d47725df7b9a1b1f73870f4")))
    idx = verifier["index"]
    metadata = idx["read"](catalog / "metadata.1.0.sjson", 4 * 1024**2)
    check(sha256(metadata).hexdigest() == idx["FIRST_SHA256"], "snapshot drift")
    packages = idx["verified"](idx["read"](catalog / "build.gradle.kts", 128 * 1024),
                               metadata, idx["FIRST_TIME"])
    core = "com.google.android.gms"
    verifier["audit"](catalog, tools, core, packages[core])
    folder = catalog / core / "263234035"
    expected = {
        "com.google.gservices.intent.action.GSERVICES_OVERRIDE":
            (core + ".gservices.provider.GservicesOverrideReceiver",
             "com.google.android.providers.gsf.permission.WRITE_GSERVICES", "@0x7f05003d"),
        core + ".phenotype.FLAG_OVERRIDE":
            (core + ".phenotype.service.FlagOverrideReceiver",
             core + ".permission.PHENOTYPE_OVERRIDE_FLAGS", "true"),
    }

    def dump(*args):
        return run([aapt, "dump", *args], capture_output=True, text=True, errors="replace",
                   timeout=60, check=True).stdout

    found = set()
    for apk in folder.glob("*.apk"):
        tree = dump("xmltree", apk, "--file", "AndroidManifest.xml")
        tree = re.sub(r"http://schemas.android.com/apk/res/android:(\w+)\(0x[0-9a-f]+\)", r"\1", tree)
        for block in re.split(r"(?m)^ {12}E: ", tree):
            if not block.startswith("receiver "):
                continue
            attrs = dict(re.findall(r"(?m)^ {14}A: (\w+)=([^ \n]+)", block))
            for action, (name, permission, enabled) in expected.items():
                if f'A: name="{action}"' not in block:
                    continue
                check(action not in found and apk.name == "base.apk"
                      and attrs.get("name") == f'"{name}"' and attrs.get("permission") == f'"{permission}"'
                      and attrs.get("process") == "@0x7f150a1a"
                      and attrs.get("enabled") == attrs.get("exported") == enabled, "unexpected receiver")
                found.add(action)
    check(found == expected.keys(), "missing receiver")
    resources = dump("resources", folder / "base.apk")
    check('resource 0x7f05003d bool/sdkLevelIsAtLeast34\n      () true\n' in resources and
          'resource 0x7f150a1a string/common_persistent_process\n      () "com.google.android.gms.persistent"\n'
          in resources, "unexpected receiver defaults")
    print("PASS both receiver declarations. Historical Core exceeds the v179 ceiling. No delivery.")


def main():
    os.umask(0o077)
    if len(sys.argv) != 8:
        sys.exit("run.py FROZEN STOCK_OUT JOINT BUILD CATALOG CACHE SCRATCH")
    *inputs, scratch = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    if (not scratch.is_dir() or scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077
            or any(scratch.is_relative_to(p) for p in [*inputs, HERE.parents[2]])
            or any(os.pathsep in str(p) for p in [*inputs, scratch])):
        sys.exit("need private external scratch and paths without classpath separators")
    frozen, stock, joint, host, catalog, cache = inputs
    require(host / "overlay/tree/frameworks/base/core/java" / PKG / "GmsHooks.java",
            "75cf72a41ae2a6ec06dd3b85567b7e8954b65119c47f6e2d543aa4e190feb51d")
    with TemporaryDirectory(dir=scratch) as name:
        tmp = Path(name)
        os.environ.clear()
        os.environ.update(HOME=name, TMPDIR=name, LC_ALL="C.UTF-8",
                          PATH=str(frozen / "prebuilts/jdk/jdk21/linux-x86/bin") + ":/usr/bin:/bin")
        receivers(stock, catalog)
        data = tmp / "delivery"
        data.mkdir()
        caps = v.build(frozen, stock, host, catalog, cache, data)
        compile_test(frozen, stock, joint / "build", caps, tmp)


if __name__ == "__main__":
    main()
