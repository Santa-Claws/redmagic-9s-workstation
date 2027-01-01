"""Offline release-policy differential. No deployment or device APIs."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
from subprocess import run
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = HERE.parent


def pin(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Re-review " + path.name)
    return path


def method(src, start):
    if src.count(start) != 1:
        raise ValueError("Unexpected method " + start)
    i = src.index(start)
    return src[i:src.index("\n    }", i) + 6]


def generate(inputs, preview, tmp):
    fw = inputs / "fw/core/java"
    java = preview / "frameworks/base/core/java"
    compat = "android/app/compat/gms/GmsCompat.java"
    gms = fw / "com/android/internal/gmscompat"
    ids = pin(fw / "android/ext/PackageId.java",
              "26457869cf6aa2b572970b37aca32763fa92e83ef32d9dd5d5c2901e006fc628")
    ext = pin(inputs / "server/PackageExtInit.java",
              "e8f0165f940f72d6880857c762349e962db192dd51c13847207899c7568012ee").read_text()
    donor = pin(fw / compat, "da265e84a52c7a0c9317218c1fa7b5ced86c70f6a14f50b300de2062f82077bc").read_text()
    off = pin(java / compat, "deb6a9b13b86d2a845ce15344477503495eb139cba75b4bd9b0082e06a8c5e79").read_text()
    sdk = pin(BASE / "sdk-identity/SdkIdentity.java.in",
              "e1ba412affe1c32073049b0a04338a0e3598951394952506b835d38a0e26cb98").read_text()
    store = pin(gms / "PlayStoreHooks.java",
                "960985dee2a81b7aabd725edb5847bd64c2ff8bc75c9bd1b2a67e58b0a5af645").read_text()
    hooks = pin(gms / "GmsHooks.java",
                "4b0d40d9952a75cceed0a624cd0c7ee820e3ac90eafb7c62188d45b6f6b6560f").read_text()
    params = pin(java / "android/content/pm/PackageInstaller.java",
                 "89539174479c3e76eb8ab4abeb05ce8224d05d72337552e7a2ad1b3831f9079b").read_text()
    calls = ["public static void maybeEnable(", "public static boolean isEnabledFor(@NonNull ApplicationInfo app)",
             "public static boolean isEnabledFor(int packageId,"]
    extra = ["public static boolean isEnabledFor(@Nullable ApplicationInfo app,", "public static boolean isGmsCore()",
             "public static boolean isGmsCompatProcess("]
    parts = {
        "ASSIGN": ext[ext.index("private int getPackageId()"):ext.rindex("}")],
        "LOCAL": sdk[sdk.index("private static final String CORE"):sdk.index("private static boolean ownerApp")]
               + sdk[sdk.index("private static boolean matches"):sdk.index("public static String requireRole")],
        "ACTIVATE": next(s for s in donor.splitlines() if "String GMSCOMPAT_PROCESS_SUFFIX =" in s)
                  + "\n".join(method(donor, key) for key in calls + extra),
        "PREVIEW": "\n".join(method(off, key) for key in calls),
        "SET": method(hooks, "static void setConfig("),
        "ADJUST": method(store, "public static void adjustSessionParams("),
        "MAX": next(s for s in params.splitlines() if "public long maxAllowedVersion =" in s),
    }
    fixture = (HERE / "Release.java.in").read_text()
    for key, value in parts.items():
        fixture = fixture.replace("/*" + key + "*/", value)
    out = tmp / "Release.java"
    out.write_text(fixture)
    return ids, out


def test(frozen, stock, inputs, preview, upstream, catalog, cache, tmp):
    tools = stock / "host/linux-x86/bin"
    sdk_tools = frozen / "prebuilts/sdk/tools/linux"
    jdk = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    jar = pin(stock / "soong/.intermediates/frameworks/base/framework-minus-apex/android_common/combined/framework.jar",
              "91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4")
    sig = pin(tools.parent / "framework/apksigner.jar",
              "3eddf6fcaf31c0fcbfab9998cbf75962becd8bc480ea433a0d740a02b20684a7")
    sdk = pin(frozen / "prebuilts/sdk/36/public/android.jar",
              "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    pin(tools / "aapt2", "b1780a9109c450912a75cd3b6ff7e8eac9cb02533bd771f0bdc43762c38e9811")
    pin(tools / "apksigner", "b47549e373b895ce6ca620d0c7887e674d9615ffa837a86ac601dcfd04adb0f0")
    pin(BASE / "play-index.py", "27f93f6980dd8e557dc418a2cc27045c0f4984393471865a1b1eb0558698bba1")
    apks = runpy.run_path(str(pin(BASE / "play-apks.py",
                           "fcc9d3e862f79f8eff5f79605be1a65ff0ebf2466d47725df7b9a1b1f73870f4")))
    pin(BASE / "update-policy/audit.py", "88aeec716c68a1d9b9666a0f10ecd6bef385106b73976b8d6a5c694cff260acb")
    pin(BASE / "catalog-plan/Origins.java.in", "72b4380a2b1100425c3ca4241fd53a0b1e3a975ffa8501adeb8dbc4cee047372")
    origins = pin(BASE / "catalog-plan/origins.py", "ef674cde84e501d824ae5b02de19734bab52108986f06e627deed883ad9ca9c1")
    pin(BASE / "config-candidate/check.py",
        "b6263f5236b35b619f77b67f6d68ed1fd707bb803f137a52ec9ee56fe1a896c8")
    opts = dict(cwd=tmp, check=True, timeout=120)
    # dictionary.build runs the same pinned holder verifier before the installed
    # selection and parser tests. Keep PM fixtures off the signing replay classpath.
    source = pin(BASE / "sdk-foundation/dictionary.py",
                 "7796c950ff99267cd2d4b0eb5f1c7ea18ef1095ec719799fd3e8b427f31e290a")
    sys.path.insert(0, str(source.parent))
    import dictionary
    delivery = tmp / "delivery"
    delivery.mkdir()
    if preview.parent.name != "overlay" or preview.name != "tree":
        raise ValueError("Need joint host overlay/tree")
    dictionary.build(frozen, stock, preview.parents[1], catalog, cache, delivery)
    idx = apks["index"]
    data = idx["read"](catalog / "metadata.1.0.sjson", 4 * 1024**2)
    idx["require"](sha256(data).hexdigest() == idx["FIRST_SHA256"], "Snapshot mismatch")
    packages = idx["verified"](idx["read"](catalog / "build.gradle.kts", 128 * 1024), data, idx["FIRST_TIME"])
    versions, args = [], []
    for name, (version, _, _) in apks["EXPECTED"].items():
        apks["audit"](catalog, tools, name, packages[name])
        versions.append(version)
        args.extend([str(version), catalog / name / str(version) / "base.apk"])
    policy = runpy.run_path(str(BASE / "update-policy/audit.py"))
    row = (delivery / "179").read_text().split("[[versionMap]]", 1)[1].split("[[", 1)[0]
    caps = tuple(map(int, row.split("[1008]")[1].split()))
    idx["require"](caps == policy["CAPS"] and tuple(versions) == policy["REVIEWED"], "Policy inputs drift")
    cp = f"{tmp}:{jar}:{sig}:{sdk}"
    run([jdk / "javac", "-proc:none", "-cp", cp, "-d", tmp, *generate(inputs, preview, tmp)], **opts)
    pkg = dictionary.PKG + "."
    run([jdk / "java", "-cp", cp, pkg + "Release", *args, *map(str, caps)], **opts)
    # Compile trusted code against API 36 before bringing host Android fixtures in.
    javac = [jdk / "javac", "--release", "17", "-proc:none", "-sourcepath", "", "-d", tmp]
    run([*javac, "-cp", f"{delivery}/app:{sdk}", delivery / "Snapshot.java",
         delivery / "Caps.java", HERE / "StoreLimits.java"], **opts)
    cp = f"{delivery}/test:{delivery}/app:{tmp}:{sdk_tools}/lib/apksigner.jar:{jar}:{sdk}"
    run([*javac, "-cp", cp, HERE / "RefreshTest.java"], **opts)
    (tmp / "holder.apk").write_bytes((delivery / "holder.apk").read_bytes())
    run([jdk / "java", "-cp", cp, pkg + "RefreshTest", *map(str, caps)], **opts)
    run([sys.executable, "-IB", origins, frozen, preview, upstream], **opts)


def main():
    os.umask(0o077)
    if len(sys.argv) != 9:
        sys.exit("run.py FROZEN STOCK_OUT INPUTS PREVIEW_TREE UPSTREAM CATALOG CACHE SCRATCH")
    *paths, scratch = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    if (not scratch.is_dir() or scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077
            or any(scratch.is_relative_to(p) for p in [*paths, HERE.parents[2]])
            or any(os.pathsep in str(p) for p in [*paths, scratch])):
        sys.exit("Need private external scratch and paths without classpath separators")
    with TemporaryDirectory(dir=scratch) as name:
        os.environ.clear()
        os.environ.update(HOME=name, TMPDIR=name, LC_ALL="C.UTF-8",
                          PATH=str(paths[0] / "prebuilts/jdk/jdk21/linux-x86/bin") + ":/usr/bin:/bin")
        test(*paths, Path(name))


if __name__ == "__main__":
    main()
