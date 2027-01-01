"""Offline comparison against the 1011 parser and the real joined framework data classes."""
import base64
from hashlib import sha256
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PREVIEW = ROOT / "services-config-client/test.py"
if sha256(PREVIEW.read_bytes()).hexdigest() != "397c74b9d7bfe641fbc810f8377112edbe54a29a928a54400773e97a8e7476d1":
    raise ValueError("review client inputs")
prior = run_path(str(PREVIEW))
wire, host = prior["wire"], prior["reader"]["host"]
pin, check, write = wire.pinned, wire.check, wire.write
PKG, REVIEW = prior["PKG"], prior["REVIEW"]
UP = Path("app/grapheneos/gmscompat")
PARSER = "GmsCompatConfigParser.java"
PINS = {
    PARSER: "fbd5d586bec67cbbbec9c69f9cfdc71bb2a6d29f2dabbf506f764b6391909821",
    "PinnedHolder.java": "272b85aeefe514d61141b78f981227a8a190526525ee14ae7314697d1ba9783c",
}
REF = "58868d40adfd705913327e82c4be42f129793db5a56b16dee4e6583daf6742f3"
PACKAGE = "package com.android.internal.gmscompat.review;"
OLD = "package org.redmagicworkstation.holderparser;"


def replace(source, before, after):
    check(source.count(before) == 1, "review transformation")
    return source.replace(before, after)


def generate(delivery):
    files = {f: pin(delivery / f, h).read_text() for f, h in PINS.items()}
    parser = files[PARSER].split("\n/*", 1)[0]
    check("class GmsCompatConfig {" not in parser and "class StubDef {" not in parser
          and parser.strip().endswith("}"), "data classes not stripped")
    parser = replace(parser, OLD, PACKAGE + """
import com.android.internal.gmscompat.GmsCompatConfig;
import com.android.internal.gmscompat.StubDef;
import com.android.internal.gmscompat.flags.GmsFlag;""")
    parser = replace(parser, "final long selfVersionCode = 1009L;", "final long selfVersionCode = 1011L;")
    parser = replace(parser, "return parser.invalid ? null : result;", """if (parser.invalid) return null;
        result.version = 179L;
        return result;""")
    holder = replace(files["PinnedHolder.java"], OLD, PACKAGE + """
import com.android.internal.gmscompat.GmsCompatConfig;""")
    check(holder.count("PinnedHolder") == 2, "holder type")
    holder = holder.replace("PinnedHolder", "TypedHolder")
    holder = replace(holder, "static byte[] readSnapshot(", "static GmsCompatConfig readSnapshot(")
    holder = replace(holder, """            require(GmsCompatConfigParser.inspect(new String(config,
                    java.nio.charset.StandardCharsets.UTF_8)) != null);
            initial.recheck(pm);
            return config;""", """            GmsCompatConfig result = GmsCompatConfigParser.inspect(new String(config,
                    java.nio.charset.StandardCharsets.UTF_8));
            require(result != null);
            initial.recheck(pm);
            return result;""")
    result = {PARSER: parser, "TypedHolder.java": holder, "TypedReview.java": (HERE / "TypedReview.java").read_text()}
    for bad in (".stubOutMethod(", ".shouldSpoofSelfPermissionCheck(", ".applyTo", "GmsHooks",
                "Log.", "Class.forName", ".setComponentEnabledSetting(", "System.exit(", "sendBroadcast",
                ".getDeclared", "getContentResolver(", "import android.os.Parcel", ".asBinder("):
        check(all(bad not in s for s in result.values()), "unwanted action " + bad)
    return result


def adapt(source):
    # No delivery to a listener until all three gates agree.
    before = "                caps = reader.review(process, new Binder());\n            }"
    return replace(source, before, before + """
            TypedReview.read(context, process, () -> current(READING) && endpoint.isBinderAlive(), caps);""")


def inputs(out, build, session):
    for name, expected in prior["JOINED"].items():
        if name.split("$")[0].split(".")[0] not in ("GmsCompatConfig", "StubDef", "flags/GmsFlag"):
            continue
        target = out / "deps" / PKG / name
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.write_bytes(pin(build / "classes" / PKG / name, expected).read_bytes())
    check(len(list((out / "deps").rglob("*.class"))) == 8, "type inventory")
    for file, expected in prior["SESSION"].items():
        write(out / REVIEW / file, pin(session / REVIEW / file, expected).read_text())
    source = pin(ROOT / "services-session/ReviewSession.java",
                 "aea9ec3a1bfc38ca07bffab6cdb2408c41b35a0c7e813b2e085dee8e78860e5f")
    write(out / REVIEW / source.name, adapt(source.read_text()))


def stage(out, build, session, source, delivery):
    inputs(out, build, session)
    for name, text in generate(delivery).items():
        write(out / REVIEW / name, text)
    # The reference parser is unchanged. These host fixtures only provide the app version,
    # release build mode and names of entry points that this test never calls.
    write(out / UP / PARSER, pin(source / "src" / UP / PARSER, REF).read_text())
    write(out / UP / "Reference.java", (HERE / "Reference.java.in").read_text())
    write(out / PKG / "GmsInfo.java", "package com.android.internal.gmscompat; public class GmsInfo {}")
    write(out / "android/app/compat/gms/GmsCompat.java", """package android.app.compat.gms;
public final class GmsCompat {
    public static boolean isEnabled() { return false; }
    public static android.content.Context appContext() { throw new AssertionError(); }
}
""")
    body = base64.b64encode(pin(delivery / "179", wire.HOLDER).read_bytes()).decode("ascii")
    test = replace((HERE / "TypedTest.java.in").read_text(), "REVIEWED_BYTES", body)
    write(out / REVIEW / "TypedTest.java", test)


    write(out / REVIEW / "InstalledTest.java", (HERE / "InstalledTest.java.in").read_text())
    suite = pin(ROOT / "services-session/SessionTest.java.in",
                "669e27eaced4a01341c3c646be611f40ae8f204ba8286b5d771572e8b7ebc517").read_text()
    suite = replace(suite, "@Config(", "@Config(shadows={InstalledTest.PlatformSigningInfo.class, InstalledTest.Incremental.class}, ")
    suite = replace(suite, "        Fake(String process) {", """
        @Override public String getPackageName() { return process; }
        Runnable local = () -> {};
        int copies;
        @Override public java.io.File getCacheDir() {
            copies++;
            local.run();
            return super.getCacheDir();
        }

        Fake(String process) {""")
    suite = replace(suite, "            assertEquals(3, f.snapshots);",
                    "            assertEquals(1, f.copies);\n            assertEquals(3, f.snapshots);")
    insert = (HERE / "InFlight.java.in").read_text()
    suite = replace(suite, "    @Test public void onlyValidatedPairsReachResult()",
                    insert + "\n    @Test public void onlyValidatedPairsReachResult()")
    write(out / REVIEW / "SessionTest.java", suite)


def dex(frozen, system, build, session, delivery, tmp):
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    javac = pin(jdk / "javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    java = pin(jdk / "java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    pin(system / "lib/modules", "2ada6a6722c34e8061085d402088b907809575dafa36c73ef2e08ca29e37399a")
    sdk = pin(frozen / "prebuilts/sdk/36/public/android.jar",
              "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    r8 = pin(frozen / "prebuilts/r8/r8.jar",
             "c0bd33d6754d3402a6c4a197c44e3d39de0f6545a9c689d420f2c577e6cc7511")
    vm = [java, "-Xmx512m", "-XX:ActiveProcessorCount=2", "-cp", r8]
    env = dict(PATH="/usr/bin:/bin", JAVA_HOME=str(jdk.parent), TMPDIR=str(tmp), HOME=str(tmp), LC_ALL="C.UTF-8")

    def run(*args):
        subprocess.run(args, cwd=tmp, env=env, stdin=subprocess.DEVNULL, check=True, timeout=90)

    def archive(name, folder):
        with ZipFile(tmp / name, "x") as jar:
            for f in sorted(folder.rglob("*.class")):
                jar.writestr(ZipInfo(str(f.relative_to(folder))), f.read_bytes())

    src = tmp / "src"
    inputs(src, build, session)
    for name, content in generate(delivery).items():
        write(src / REVIEW / name, content)
    archive("model.jar", src / "deps")
    sources = sorted(src.rglob("*.java"))
    check(len(sources) == 9, "review inputs")
    run(javac, "-J-Xmx384m", "-proc:none", "--system", system, "-XDstringConcat=inline",
        "-source", "17", "-target", "17", "-cp", str(sdk) + os.pathsep + "model.jar", "-sourcepath", "",
        "-d", "classes", *sources)
    archive("client.jar", tmp / "classes")
    libs = ["--lib", sdk, "--lib", "model.jar"]
    run(*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", *libs,
        "--output", "review.zip", "client.jar")
    run(*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check",
        *libs, "--source", "review.zip")
    with ZipFile(tmp / "review.zip") as jar:
        check(jar.namelist() == ["classes.dex"], "review DEX entries")
        data = jar.read("classes.dex")
    for action in (b"stubOutMethod", b"shouldSpoofSelfPermissionCheck", b"applyToPhenotypeMap",
                   b"setComponentEnabledSetting", b"sendBroadcast", b"GmsHooks", b"getContentResolver",
                   b"requestPermissions"):
        check(action not in data, "unexpected review action")
    for required in (b"getVerifiedSigningInfo", b"TypedHolder", b"GmsCompatConfig;", b"parseStubDef",
                     b"ReviewSession", b"TypedReview"):
        check(required in data, "missing review checks")
    digest = sha256(data).hexdigest()
    check(digest == "91928fed7720ecb8cb18864153987abcb3f41018b0035a5b89c2b782539b5b92", "typed reader drift")
    print("Typed client DEX", digest, flush=True)


def main(frozen, system, build, session, source, delivery, cache, deps, scratch):
    holder = "app.grapheneos.gmscompat.config"
    apk = pin(cache / "base.apk", "4a6d49e99c7b72b4d780780da40aec87a992fcba810b1aa30cb1ab64b61e5ee4")
    with TemporaryDirectory(dir=host.private(scratch)) as path:
        dex(frozen, system, build, session, delivery, Path(path))
        directory = Path(path) / holder
        directory.mkdir(mode=0o700)
        (directory / "base.apk").write_bytes(apk.read_bytes())
        (directory / "base.apk").chmod(0o600)
        host.run(frozen, deps, scratch, lambda out: stage(out, build, session, source, delivery),
                 "com.android.internal.gmscompat.review.TypedTest",
                 "com.android.internal.gmscompat.review.InstalledTest",
                 "com.android.internal.gmscompat.review.SessionTest", apk_clusters={holder: directory})


if __name__ == "__main__":
    if len(sys.argv) != 10:
        sys.exit("test.py FROZEN SDK_SYSTEM JOINED SESSION_SRC COMPANION_1011 DELIVERY CACHE OFFLINE_DEPS PRIVATE_SCRATCH")
    main(*(Path(v).resolve(strict=True) for v in sys.argv[1:]))
