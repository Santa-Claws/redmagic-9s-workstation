"""Android 16 foreground review. Works offline with the typed reader's inputs."""
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PRIOR = ROOT / "services-config-full/test.py"
if sha256(PRIOR.read_bytes()).hexdigest() != "9e2de48f904b31188e7775716712e23a0d9a63fa5e9e34b3c91ca010f763c8b4":
    raise ValueError("review changed typed reader")
full = run_path(str(PRIOR))
pin, check, host, write, REVIEW = (full[x] for x in ("pin", "check", "host", "write", "REVIEW"))


def budget(source):
    replace = full["replace"]
    source = replace(source, "    void begin() {", """    void begin() {
        beginBefore(Long.MAX_VALUE);
    }

    void beginBefore(long latest) {""")
    source = replace(source, "        deadline = SystemClock.elapsedRealtime() + LIMIT_MS;",
                     """        long now = SystemClock.elapsedRealtime();
        deadline = Math.min(now + LIMIT_MS, latest);
        if (deadline <= now) {
            finish(Result.TIMED_OUT, null);
            return;
        }""")
    return replace(source, "main.postDelayed(timeout, LIMIT_MS)", "main.postDelayed(timeout, deadline - now)")


def extra(src):
    staged = src / REVIEW / "ReviewSession.java"
    staged.write_text(budget(staged.read_text()))
    pin(ROOT / "services-config-full/TypedReview.java",
        "2d58e29c45d5330073ac27da466435f2ef28a9e124d108ba5315c457624ab39f")
    peer = pin(ROOT / "services-peer/ReviewPeer.java",
               "e7d17da8bfb97784f06808daee9a67838856dc5e14a4b0c08c1df3b664a9afeb")
    for item in (peer, HERE / "FirstResume.java"):
        write(src / REVIEW / item.name, item.read_text())


def stage(src, build, session, source, delivery):
    full["stage"](src, build, session, source, delivery)
    extra(src)
    path = src / REVIEW / "SessionTest.java"
    template = "    @Test public void onlyValidatedPairsReachResult()"
    path.write_text(full["replace"](path.read_text(), template,
                                    (HERE / "Scenarios.java.in").read_text() + "\n" + template))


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
    full["inputs"](src, build, session)
    extra(src)
    for name, content in full["generate"](delivery).items():
        write(src / REVIEW / name, content)
    archive("model.jar", src / "deps")
    sources = sorted(src.rglob("*.java"))
    check(len(sources) == 11, "review inputs")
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
                     b"ReviewSession", b"TypedReview", b"onActivityPostResumed", b"ReviewPeer"):
        check(required in data, "missing review checks")
    digest = sha256(data).hexdigest()
    print("Foreground client DEX", digest, flush=True)
    check(digest == "3542b323ab5a204186af17c3d2748c7562087a76eab830f7bf8feae47ca9b74b", "review DEX drift")
    javap = pin(jdk / "javap", "1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf")
    listing = subprocess.check_output([javap, "-p", "-c", "-classpath", "client.jar",
                                       "com.android.internal.gmscompat.review.FirstResume"],
                                      cwd=tmp, env=env, text=True, stdin=subprocess.DEVNULL, timeout=20)
    check("void afterCreate(android.app.Application);\n    Code:\n       0: return\n\n" in listing,
          "lifecycle hook is active")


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
                 "com.android.internal.gmscompat.review.SessionTest", apk_clusters={holder: directory})


if __name__ == "__main__":
    if len(sys.argv) != 10:
        sys.exit("test.py FROZEN SDK_SYSTEM JOINED SESSION_SRC COMPANION_1011 DELIVERY CACHE OFFLINE_DEPS PRIVATE_SCRATCH")
    os.umask(0o077)
    main(*(Path(v).resolve(strict=True) for v in sys.argv[1:]))
