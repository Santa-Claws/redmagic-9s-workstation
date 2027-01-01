"""Verify the inert SDK 36 provider and build two disposable unsigned fixture APKs."""
from argparse import ArgumentParser
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
BASE = "org.redmagicworkstation.rpctrial"
APP = "app.grapheneos.gmscompat"
DEX = {
    "inert": "64790cbe6d66608af3096190cad9ebdc21c5dfb989adbabe028fdd011b4b46fc",
    "receiver": "4c8e80ecad9faffb55920154e51bf08a73eb5186e6474a428e83a79fa4a96ab0",
    "client": "48f8eeee1565289a80f14cf625c2800af72d41c4e8e8c74dfde174b54f6c39dc",
}
# Include even implicit manifest attributes added by the pinned aapt2.
MANIFEST = {
    "inert": "bd43a5d6b2614072389c975a4c12dfa25823582b63dff4c9627c06f70b163fac",
    "receiver": "3d93ee943034e1bc5ffcc13fee238b563bc3418ae771d4a8e4b14c3a80d0348c",
    "client": "624b65664f6b107bbc4689c395dffff92d5f15df5ef9500d07c6e1514dd540e8",
}
PINS = runpy.run_path(str(HERE.parent / "sdk-identity-trial/build.py"))["PINS"]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def pinned(path, pin):
    check(path.resolve(strict=True) == path and sha256(path.read_bytes()).hexdigest() == pin,
          "unexpected " + path.name)
    return path


def framework(tree):
    origin = tree / "frameworks/base/core/java/com/android/internal/gmscompat"
    caller = pinned(origin / "GmsCompatApp.java",
                    "8137d934db0d18d558b9f2f7959cdff3752b6ac1169bd241da168cdfcdfa54fa").read_text()
    trust = pinned(origin / "GmsCompatTrust.java",
                   "a9898bb7825afa08cc194bbf8cdd38579cd95f0afc8f4957e3a1c9fe77854e7f").read_text()
    for item in ('KEY_BINDER = "binder"', 'RPC_PROVIDER_AUTHORITY = PKG_NAME + ".RpcProvider"',
                 "RPC_GET_BINDER_IGms2Gca = 0", "RPC_GET_BINDER_IClientOfGmsCore2Gca = 1",
                 "callRpcProvider(GmsCompat.appContext(), which, null, null)"):
        check(item in caller, "framework contract changed")
    check("APP_PIN = null;" in trust and "MATCH_SYSTEM_ONLY" in trust and "!p.directBootAware" in trust,
          "factory requirement changed")


def manifest(kind):
    prod, client = kind == "inert", kind == "client"
    package = APP if prod else BASE + "." + kind
    version = 1009 if prod else 1
    peer = "receiver" if client else "client"
    query = "" if prod else f'<queries><package android:name="{BASE}.{peer}"/></queries>'
    if client:
        entry = f'<activity android:name="{BASE}.Run" android:exported="true" android:excludeFromRecents="true"/>'
    else:
        entry = f"""<provider android:name="{APP}.RpcProvider" android:authorities="{package}.RpcProvider"
            android:directBootAware="true" android:exported="true" android:grantUriPermissions="false"/>"""
    return f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
        package="{package}" android:versionCode="{version}">
        <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
        {query}
        <application android:allowBackup="false">{entry}</application>
    </manifest>"""


def inspect(kind, data, dex):
    check(sha256(dex).hexdigest() == DEX[kind], "unreviewed DEX")
    check(sha256(data.encode("utf-8")).hexdigest() == MANIFEST[kind], "unreviewed manifest")
    prod, client = kind == "inert", kind == "client"
    package = APP if prod else BASE + "." + kind
    expected = ["manifest", "uses-sdk"] + ([] if prod else ["queries", "package"])
    expected += ["application", "activity" if client else "provider"]
    check(re.findall(r"^ *E: ([^ ]+)", data, re.M) == expected, "components changed")
    check(all(x not in data for x in ("permission", "debuggable", "testOnly", "persistent", "forceQueryable",
                                      "sharedUserId", "intent-filter", "android:process", "android:hasCode")),
          "manifest flags")
    check(f'package="{package}"' in data and all(re.search(r":" + key + r"\(\w+\)=" + val + r"$", data, re.M)
          for key, val in (("allowBackup", "false"), ("exported", "true"), ("minSdkVersion", "36"),
                           ("targetSdkVersion", "36"), ("versionCode", "1009" if prod else "1"))),
          "manifest mismatch")
    if client:
        check(BASE.encode() + b".RUN" in dex and b"SdkIdentity;" not in dex, "client contents")
        return
    check(f'"{package}.RpcProvider"' in data and f'"{APP}.RpcProvider"' in data
          and re.search(r":directBootAware\(\w+\)=true$", data, re.M)
          and re.search(r":grantUriPermissions\(\w+\)=false$", data, re.M), "provider mismatch")
    for marker in (b"SdkIdentity;", b"RpcProvider;", b"RPC_SHAPE", b"RPC_ROLE", b"RPC_DISABLED"):
        check(marker in dex, "missing provider gate")
    for marker in (b"BinderGms2Gca", b"BinderClientOfGmsCore2Gca", b"maybeInit", b"Notifications",
                   b"startService", b"getSharedPreferences", b"grantUriPermission", b"loadLibrary"):
        check(marker not in dex, "unexpected startup or bridge")
    for marker in (BASE.encode(), b"RPC_PAIR", b"putBinder"):
        check((marker in dex) == (not prod), "receipt variant mismatch")


def build(frozen, work, out):
    pre = frozen / "prebuilts"
    sdk, aapt, align, d8 = [pinned(Path(os.path.normpath(pre / "sdk" / name)), pin) for name, pin in PINS.items()]
    jdk = pre / "jdk/jdk21/linux-x86"
    java = pinned(jdk / "bin/java", "cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842")
    javac = pinned(jdk / "bin/javac", "18351d7a271f6b8bd17f9e8fef6bb04baa7cf008cbc8a3a782a93a2f5c48ecfa")
    pinned(jdk / "lib/modules", "4bddbec43a2fbf497528b9b0227a285e80c015c825921dc7a4181bdb4176ad36")
    identity = pinned(HERE.parent / "sdk-identity/SdkIdentity.java.in",
                      "e1ba412affe1c32073049b0a04338a0e3598951394952506b835d38a0e26cb98")
    helper = work / "SdkIdentity.java"
    shutil.copyfile(identity, helper)
    opts = dict(cwd=work, timeout=60, env={"HOME": str(work), "PATH": "/usr/bin:/bin", "TMPDIR": str(work),
                                         "LC_ALL": "C.UTF-8"})
    for kind in ("inert", "receiver", "client"):
        stage = work / kind
        stage.mkdir()
        xml = stage / "AndroidManifest.xml"
        xml.write_text(manifest(kind))
        if kind == "client":
            sources = [HERE / "trial/Run.java"]
        else:
            sources = [HERE / "RpcProvider.java", helper, HERE / ("Receipt.java" if kind == "inert"
                                                                   else "trial/Receipt.java")]
        classes = stage / "classes"
        subprocess.run([javac, "-J-XX:-UsePerfData", "-J-XX:ActiveProcessorCount=2", "--release", "17",
                        "-proc:none", "-sourcepath", "", "-cp", sdk, "-d", classes, *sources], check=True, **opts)
        subprocess.run([java, "-Xmx384m", "-XX:-UsePerfData", "-XX:ActiveProcessorCount=2", "-cp", d8,
                        "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk, "--output", stage,
                        *sorted(classes.rglob("*.class"))], check=True, **opts)
        raw = stage / "raw.apk"
        subprocess.run([aapt, "link", "-I", sdk, "--manifest", xml, "-o", raw], check=True, **opts)
        data = subprocess.check_output([aapt, "dump", "xmltree", raw, "--file", "AndroidManifest.xml"],
                                       text=True, **opts)
        dex = (stage / "classes.dex").read_bytes()
        inspect(kind, data, dex)
        for altered, changed in ((data, dex + b"x"), (data.replace(":allowBackup", ":debuggable"), dex),
                                 (data.replace(":name(", ":changed("), dex),
                                 (data.replace("package=", "sharedUserId="), dex)):
            try:
                inspect(kind, altered, changed)
            except ValueError:
                continue
            raise AssertionError("accepted altered manifest or code")
        print(kind, "checked", sha256(dex).hexdigest(), flush=True)
        if kind == "inert":
            continue  # The real package name never gets a combined APK.
        with ZipFile(raw, "a") as archive:
            archive.writestr(ZipInfo("classes.dex"), dex)
        apk = work / (kind + "-unsigned.apk")
        subprocess.run([align, "4", raw, apk], check=True, **opts)
        subprocess.run([align, "-c", "4", apk], check=True, **opts)
        with ZipFile(apk) as archive:
            check(sorted(archive.namelist()) == ["AndroidManifest.xml", "classes.dex", "resources.arsc"]
                  and archive.read("classes.dex") == dex, "unexpected APK contents")
    if out:
        out.mkdir(mode=0o700)
        for kind in ("receiver", "client"):
            apk = work / (kind + "-unsigned.apk")
            shutil.copyfile(apk, out / apk.name)


if __name__ == "__main__":
    os.umask(0o077)
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("frozen", type=Path)
    cli.add_argument("tree", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    if args.out:
        check(not args.out.resolve().is_relative_to(HERE.parents[2]), "choose private output")
    framework(args.tree.resolve(strict=True))
    with TemporaryDirectory() as tmp:
        build(args.frozen.resolve(strict=True), Path(tmp).resolve(), args.out)
