"""Compare two authenticated package clusters with Android 16's fresh-install metadata."""
from base64 import b64decode, b64encode
from hashlib import file_digest, sha256
import os
from pathlib import Path
import re
import runpy
from shutil import copyfileobj
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "android-lab"))
import host
from artifacts import require


def verify(path, digest):
    with path.open("rb") as f:
        require(file_digest(f, "sha256").hexdigest() == digest, "drift in " + path.name)
    return path


def copy_file(source, dest, limit):
    require(not source.is_symlink() and source.resolve(strict=True) == source and source.is_file()
            and 0 < source.stat().st_size <= limit, "unexpected input " + source.name)
    with source.open("rb") as src, dest.open("xb") as dst:
        os.fchmod(dst.fileno(), 0o600)
        copyfileobj(src, dst)
        require(dst.tell() <= limit, "input grew")


def snapshot(source, target):
    planner = HERE.parent / "sdk-split-plan"
    verify(planner / "Checks.java.in", "c98dd8dd1dcd21eb9f8d348034594f19b8e259df2d73a3ad976c6707e26ea215")
    plan = runpy.run_path(str(verify(planner / "test.py",
                         "f8a8fc6c9798b47405edace7948b8a913d527a7d25877b67516b370abbbbe459")))
    verify(HERE.parent / "play-index.py", "27f93f6980dd8e557dc418a2cc27045c0f4984393471865a1b1eb0558698bba1")
    apps = runpy.run_path(str(verify(HERE.parent / "play-apks.py",
                         "fcc9d3e862f79f8eff5f79605be1a65ff0ebf2466d47725df7b9a1b1f73870f4")))["EXPECTED"]
    for file in ("build.gradle.kts", "metadata.1.0.sjson"):
        copy_file(source / file, target / file, 4 * 1024**2)
    inputs = {}
    for name, (version, _, count) in apps.items():
        path = Path(name) / str(version)
        directory = target / path
        directory.mkdir(mode=0o700, parents=True)
        parts = {"base.apk" if key == "base" else f"split_{key}.apk" for key in plan["expected"](name)}
        require(len(parts) == count and {p.name for p in (source / path).iterdir()} == parts,
                "unexpected catalog selection")
        for part in sorted(parts):
            copy_file(source / path / part, directory / part, 512 * 1024**2)
        inputs[name] = directory
    return inputs, apps


def public_lineage(tool, file, history, env):
    # Called only after the independent API 36 signature and rotation checks on every split.
    data = subprocess.run([tool, "lineage", "--in", file, "--print-certs-pem"], check=True,
                          timeout=45, capture_output=True, env=env).stdout
    ders = [b64decode(re.sub(rb"\s+", b"", text), validate=True) for text in re.findall(
        b"-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----", data, re.S)]
    require([sha256(x).hexdigest() for x in ders] == history, "public certificate order drift")
    return ",".join('"' + b64encode(x).decode() + '"' for x in ders)


def compile_site(frozen, base, classes, javac, system, env):
    # The changed ActivityThread never enters the host test class path.
    from zipfile import ZipFile
    verify(HERE.parent / "hidden-check/probe.py",
           "5f939a1a04f695ef0adde762943c0faeceedd86b0435911e29f36ae485efcdae")
    entry = runpy.run_path(str(verify(HERE.parent / "sdk-entry/run.py",
        "0a290e16e7fef08ec87ff7d255fa69e9e6cf074bc8534a8a45051e2b1e529f68")))
    original = verify(frozen / entry["ACTIVITY"], entry["PIN"]).read_text()
    site = entry["SITE"]
    require(original.count(site) == 1 and site.count("\n") == 2, "bind site drift")
    call = "            OwnerBind.review(data, appContext);\n\n" + site.splitlines()[-1]
    shard = verify(base / "frameworks/base/framework-minus-apex/android_common/javac/framework.jar1",
                   "dc581b31433e857d843169bc3dbd2c726d40feda0d52617063ca01cafcbf08f7")
    with ZipFile(shard) as jar:
        expected = {name: jar.read(name) for name in jar.namelist() if name.endswith(".class")
                    and name[:-6].partition("$")[0] == "android/app/ActivityThread"}
    require(len(expected) == 34, "Soong reference drift")
    jars = [verify(base / name, pin) for name, pin in entry["CP"].items()]
    javap = verify(javac.with_name("javap"),
                   "1092ec926f284417f617bf7fb1d9b5d7933d778aac5f99f5293341930e128aaf")
    with TemporaryDirectory(dir=classes.parent) as test:
        root = Path(test)
        source = root / "ActivityThread.java"
        out = root / "compiled"
        source.write_text(original.replace(site, call))
        subprocess.run([javac, "-proc:none", "--system", system, "-sourcepath", "", "-cp",
                        os.pathsep.join(map(str, (classes, *jars))), "-J-Xmx512m",
                        "-XDstringConcat=inline", "-source", "21", "-target", "21", "-d", out, source],
                       cwd=root, env=env, check=True, timeout=90)
        actual = entry["files"](out)
        main = "android/app/ActivityThread.class"
        require(actual.keys() == expected.keys() and
                [k for k in expected if expected[k] != actual[k]] == [main],
                "unexpected bind site class changes")
        code = subprocess.run([javap, "-p", "-c", out / main], cwd=root, env=env,
                              stdout=-1, check=True, timeout=45, text=True).stdout.splitlines()
        calls = [i for i, line in enumerate(code) if "android/app/OwnerBind.review:" in line]
        require(len(calls) == 1, "wrong observer call count")
        start = calls[0]
        require("invokestatic" in code[start] and code[start].endswith("Landroid/app/ContextImpl;)Z")
                and code[start+1].endswith(": pop")
                and any("android/app/LoadedApk.makeApplicationInner:" in line
                        for line in code[start+2:start+10]), "unexpected observer wiring")
    print("PASS disposable bind call before makeApplicationInner, result discarded, 33 siblings unchanged")


def compile_platform(frozen, stock, out, env, identity):
    # No Robolectric classes or host-JDK APIs on the Android side.
    base = stock / "soong/.intermediates"
    system = base / "build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system"
    verify(system / "lib/modules", "9532ae1fdd74dd00a0dc4b51cb7cd2c4a3db2f95732f6e39f23bcd552c12f53b")
    verify(system / "lib/jrt-fs.jar", "a4be90296718af401080e1a2d83d786b144e170d8d8428be70d3ebf0bbe3c7e3")
    fw = verify(base / "frameworks/base/framework-minus-apex/android_common/combined/framework.jar",
                "91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4")
    javac = verify(frozen / "prebuilts/jdk/jdk21/linux-x86/bin/javac",
                   "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    subprocess.run([javac, "-proc:none", "--system", system, "-sourcepath", "", "-cp", fw,
                    "-J-Xmx384m", "-XDstringConcat=inline", "-d", out, identity,
                    HERE / "OwnerBind.java"],
                   env=env, check=True, timeout=60)
    compile_site(frozen, base, out, javac, system, env)


def trial(frozen, stock, overlay, source, deps, scratch, *, server=None, companion=1009):
    tmp = host.private(scratch)
    require(not any(tmp.is_relative_to(root) for root in (frozen, stock, overlay, source, deps)),
            "scratch overlaps an input")
    with TemporaryDirectory(dir=tmp) as td:
        root = Path(td)
        env = dict(PATH=str(frozen / "prebuilts/jdk/jdk21/linux-x86/bin") + ":/usr/bin:/bin",
                   HOME=td, TMPDIR=td, LANG="C.UTF-8")
        tools = stock / "host/linux-x86/bin"
        identity = verify(HERE / "OwnerSnapshot.java",
                          "d2797ec749f23925e74ba04a645bc152d1c885ed7df7154bd1a9ca8e8411a4e2")
        require(companion in (1009, 1011), "unknown host fixture")
        if companion == 1009:
            clusters, apps = snapshot(source, root)
            subprocess.run([sys.executable, "-IB", HERE.parent / "sdk-split-plan/test.py",
                            frozen, overlay, root, tools], env=env, check=True, timeout=360)
        else:
            update = runpy.run_path(str(verify(HERE.parent / "services-identity/prepare.py",
                "7639760bce486e7eeff6980e5d18b17f9f18c16c7d76fd1bffd9b471d860bc0c")))
            clusters, apps = update["prepare"](frozen, overlay, source, root, tools,
                                                verify, copy_file, require)
            identity = update["specialize"](identity, root / "identity" / identity.name, require)
        compile_platform(frozen, stock, root / "compiled", env, identity)
        template = (HERE / "BoundStateTest.java.in").read_text()
        require(template.count("@MERGED@") == 1, "missing process generation")
        template = template.replace("@MERGED@", "true" if companion == 1011 else "false")
        for name, directory in clusters.items():
            der = public_lineage(tools / "apksigner", directory / "base.apk", apps[name][1], env)
            key = '"@' + name + '@"'
            require(template.count(key) == 1, "fixture drift")
            template = template.replace(key, der)

        # An optional sibling trial adds a package-private system-server probe.
        if server is not None:
            template = server(frozen, stock, root, env, template, identity)

        def stage(dest):
            (dest / "BoundStateTest.java").write_text(template)
            # Test exactly the class built against the Lineage platform, never the APK code.
            compiled = root / "compiled"
            for file in compiled.rglob("*.class"):
                target = dest / "deps" / file.relative_to(compiled)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(file.read_bytes())

        host.run(frozen, deps, tmp, stage, "android.app.BoundStateTest",
                 apk_clusters=clusters)


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 7:
        sys.exit("test.py FROZEN STOCK_OUT OVERLAY_TREE CATALOG HOST_DEPS SCRATCH")
    trial(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
