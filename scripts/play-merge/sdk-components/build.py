"""Offline self-only component trial for API 36. No device or signing operations."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
BASE = "org.redmagicworkstation.componenttrial"
CORE = "com.google.android.gms"
EXPECTED = "678de1d5bcb6520d35fd63c7b284fd63ecefd831e08654454db7e75f385a587d"


def check(ok, what):
    if not ok:
        raise ValueError(what)


def pin(path, digest):
    check(sha256(path.read_bytes()).hexdigest() == digest, path.name)
    return path


def verify_core(catalog, tools, names, opts):
    # Reuse the existing signed catalog, v3, source stamp, signer lineage and split audit.
    pin(HERE.parent / "play-index.py", "27f93f6980dd8e557dc418a2cc27045c0f4984393471865a1b1eb0558698bba1")
    audit = pin(HERE.parent / "play-apks.py", "fcc9d3e862f79f8eff5f79605be1a65ff0ebf2466d47725df7b9a1b1f73870f4")
    pin(tools / "apksigner", "b47549e373b895ce6ca620d0c7887e674d9615ffa837a86ac601dcfd04adb0f0")
    pin(tools.parent / "framework/apksigner.jar", "3eddf6fcaf31c0fcbfab9998cbf75962becd8bc480ea433a0d740a02b20684a7")
    pin(tools / "aapt2", "b1780a9109c450912a75cd3b6ff7e8eac9cb02533bd771f0bdc43762c38e9811")
    run([sys.executable, "-IB", audit, catalog, tools], stdout=-1, **opts)
    found = {}
    for apk in sorted((catalog / CORE / "263234035").glob("*.apk")):
        tree = run([tools / "aapt2", "dump", "xmltree", "--file", "AndroidManifest.xml", apk],
                   stdout=-1, text=True, **opts).stdout
        for elem in re.split(r"\n +E: ", tree):
            if not elem.startswith("service "):
                continue
            attrs = dict(re.findall(r'android:(\w+)\(0x[\da-f]+\)=("[^"]+"|\S+)', elem))
            name = attrs.get("name", "").strip('"')
            if name.startswith("."):
                name = CORE + name
            if name in names:
                check(name not in found and apk.name == "base.apk", "ambiguous service")
                found[name] = attrs.get("enabled")
    check(len(names) == len(found) == 6 and [found[n] for n in names] == ["false"] + ["true"] * 5,
          "manifest defaults")
    print("Verified signed split set, six matching services and five manifest-enabled defaults")


def build(frozen, stock, joint, catalog, cache, tmp):
    parser = HERE.parent / "sdk-holder-parser"
    pin(parser / "Probe.java", "6e4c2131e00dd45766b0dbc99946de424215e156a93b40ebb0ea75b563864c07")
    trial = runpy.run_path(str(pin(parser / "build.py",
                          "52c121097ee89fb0dfdde50fd7e1da5faaed5ae06b7767340990b58e2730f2b3")))
    prior = trial["build"](frozen, stock, joint, catalog, cache, tmp)
    check(sha256(prior).hexdigest() == "82ecc0fb32051ff7e7a0c7b140c2502527dd29797ab2008b02eeae5b288af796",
          "parser replay changed")
    # Reuse only the authenticated holder bytes and the two generated sources.
    for name in ["GmsCompatConfigParser.java", "PinnedHolder.java"]:
        path = tmp / name
        path.write_text(path.read_text().replace("package " + trial["BASE"] + ";", "package " + BASE + ";"))
    pre = frozen / "prebuilts"
    jdk = pre / "jdk/jdk21/linux-x86/bin"
    tools = pre / "sdk/tools/linux/bin"
    sdk = pre / "sdk/36/public/android.jar"
    opts = dict(cwd=tmp, check=True, timeout=180, env=dict(PATH=str(jdk) + ":/usr/bin:/bin", HOME=str(tmp),
                TMPDIR=str(tmp), LC_ALL="C.UTF-8", JAVA_TOOL_OPTIONS="-Xmx384m -XX:ActiveProcessorCount=2"))
    cc = [jdk / "javac", "-proc:none", "--release", "17", "-sourcepath", "", "-cp", sdk,
          "GmsCompatConfigParser.java", HERE / "Projection.java"]
    shims = [HERE.parent / "parser" / (n + ".java") for n in ("Build", "SparseArray", "ArrayMap", "ArraySet")]
    run([*cc, "-d", "local", *shims, HERE / "Smoke.java"], **opts)
    names = run([jdk / "java", "-cp", "local", BASE + ".Smoke"], stdout=-1, text=True, **opts).stdout.splitlines()
    print("Projection passed 21 negative controls")
    verify_core(catalog, stock / "host/linux-x86/bin", names, opts)
    run([*cc, "-d", "client", "PinnedHolder.java", HERE / "Run.java"], **opts)
    vm = [jdk / "java", "-cp", pre / "r8/r8.jar"]
    run([*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
         "--output", "client.zip", *sorted((tmp / "client").rglob("*.class"))], **opts)
    run([*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check", "--lib", sdk,
         "--source", "client.zip"], **opts)
    with ZipFile(tmp / "client.zip") as z:
        check(z.namelist() == ["classes.dex"], "DEX inventory")
        dex = z.read("classes.dex")
        check(b"setComponentEnabledSettings" in dex and b"getVerifiedSigningInfo" in dex and
              not any(s in dex for s in (b"startService", b"startActivity", b"Ljava/net/", b"forName",
                                       b"Ljava/lang/reflect/", b"Landroid/util/Log;", b"ClassLoader",
                                       b"setApplicationEnabledSetting", b"setComponentEnabledSetting\0")), "DEX operations")
    services = "".join(f'<service android:name=".Run$Slot{i}" android:exported="false" '
                       f'android:enabled="{str(i != 0).lower()}"/>' for i in range(len(names)))
    manifest = f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
        package="{BASE}" android:versionCode="1">
      <uses-sdk android:minSdkVersion="36" android:targetSdkVersion="36"/>
      <application android:allowBackup="false">
        <activity android:name=".Run" android:exported="true" android:excludeFromRecents="true"/>
        {services}
      </application>
    </manifest>"""
    (tmp / "AndroidManifest.xml").write_text(manifest)
    run([tools / "aapt2", "link", "-I", sdk, "--manifest", "AndroidManifest.xml", "-o", "components.apk"], **opts)
    with ZipFile(tmp / "components.apk", "a") as z:
        z.writestr(ZipInfo("classes.dex"), dex)
        z.writestr(ZipInfo("assets/holder.bin"), (tmp / "holder.apk").read_bytes())
    run([tools / "zipalign", "4", "components.apk", "aligned.apk"], **opts)
    run([tools / "zipalign", "-c", "4", "aligned.apk"], **opts)
    tree = run([tools / "aapt2", "dump", "xmltree", "--file", "AndroidManifest.xml", "aligned.apk"],
               stdout=-1, text=True, **opts).stdout
    check(re.findall(r"^ *E: ([^ ]+)", tree, re.M) == ["manifest", "uses-sdk", "application", "activity"]
          + ["service"] * 6 and "permission" not in tree.lower() and CORE not in tree and
          re.findall(r"android:exported\(.*?\)=(\w+)", tree) == ["true"] + ["false"] * 6, "trial manifest")
    with ZipFile(tmp / "aligned.apk") as z:
        check(sorted(z.namelist()) == ["AndroidManifest.xml", "assets/holder.bin", "classes.dex", "resources.arsc"]
              and z.read("classes.dex") == dex and z.read("assets/holder.bin") == (tmp / "holder.apk").read_bytes(),
              "trial entries")
    return (tmp / "aligned.apk").read_bytes()


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("frozen", "stock", "joint7", "catalog", "cache", "output"):
        cli.add_argument(arg, type=Path)
    *paths, out = vars(cli.parse_args()).values()
    check(not out.exists() and not out.is_symlink() and not out.resolve().is_relative_to(HERE.parents[2]),
          "choose a fresh private path")
    with TemporaryDirectory() as temp:
        data = build(*(p.resolve(strict=True) for p in paths), Path(temp).resolve())
        digest = sha256(data).hexdigest()
        print("Unsigned trial APK", digest)
        check(digest == EXPECTED, "unexpected APK")
        with out.open("xb") as stream:
            stream.write(data)
