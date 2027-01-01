"""Authenticate v179, replay strict host validation and build an inert SDK parser trial."""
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
BASE = "org.redmagicworkstation.holderparser"
OLD = "org.redmagicworkstation.holdercheck"
PARSER = "GmsCompatConfigParser.java"
APP = "app.grapheneos.gmscompat"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def pin(path, expected):
    check(sha256(path.read_bytes()).hexdigest() == expected, path.name)
    return path


def replay(frozen, stock, build, tmp, opts):
    # Keep the original framework and the projected method-name stubs host-only.
    r = runpy.run_path(str(pin(HERE.parent / "local-policy/replay.py",
        "dfb7a380f06da329519689d38f11616ee0bed3be5a7e19d43a2628576a09c31f")))
    tree = build / "overlay/tree"
    parser = pin(tree / "packages/apps/GmsCompat/src/app/grapheneos/gmscompat" / PARSER,
                 "cd7b24689f8c2c98d2cfed1dc161464556f6a7507e490db8c476d22e446c56a7")
    asset = pin(tree / "packages/apps/GmsCompat/assets/gmscompat_config",
                "e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244")
    (tmp / "170").write_bytes(asset.read_bytes())
    classes = r["checked_tree"](build / "classes", r["FRAMEWORK"][7])
    jars = [pin(stock / "soong/.intermediates" / n, h) for n, h in r["CP"].items()]
    cp = ":".join(map(str, [classes, *jars]))
    jdk = frozen / "prebuilts/jdk/jdk25/linux-x86/bin"
    fixtures = sorted((HERE.parent / "parser").glob("*.java"))
    check(sha256(b"".join(f.read_bytes() for f in fixtures)).hexdigest() ==
          "fe4814da6b62413664c92eb0630af884ab0324efb7f8e8f39f199ee11aaa1be2", "host fixtures")
    candidate = pin(HERE.parent / "config-candidate/Candidate.java",
                    "b1e6c64363fe9400fe9513159c8129d5a1b97ea91c9f3857b6b7e45f029fca2a")
    run([jdk / "javac", "-proc:none", "-sourcepath", "", "-cp", cp, "-d", "host",
         *fixtures, parser, candidate, HERE / "Surface.java"], **opts)
    for v in ("170", "179"):
        run([jdk / "java", "-cp", "host:" + cp, "PublicApi", v], **opts)
    host = [jdk / "java", "-cp", "api:host:" + cp]
    run([*host, APP + ".Candidate"], **opts)
    surface = run([*host, APP + ".Surface"], stdout=-1, **opts).stdout
    names = surface.decode("ascii").splitlines()
    check(len(names) == 120 and all(re.fullmatch(r"[a-zA-Z0-9.$_]+(#[a-zA-Z0-9$_]+)?", n)
                                   for n in names), "unexpected validation inventory")
    check(sha256(surface).hexdigest() == "1d497b6035173ccb7fc87e6c074340a55eadae145305a67fe5a810daeda38d99",
          "validated names changed")
    return parser.read_text(), names


def adapt(tree, parser, names):
    source = "package " + BASE + ";\n" + """
import android.content.pm.PackageManager;
import android.os.Build;
import android.util.*;
import android.util.Base64;
import java.util.*;
import java.util.regex.*;
import java.io.InvalidObjectException;

final class GmsCompatConfigParser {
    private static final Set<String> REVIEWED = Set.of(
""" + ",\n".join('        "' + name + '"' for name in names) + """
    );
    private static final boolean strict = true;
    private boolean invalid;

    static GmsCompatConfig inspect(String text) {
        var parser = new GmsCompatConfigParser();
        var result = new GmsCompatConfig();
        parser.parse(parseLines(text), result);
        return parser.invalid ? null : result;
    }
"""
    source += parser[parser.index("    private void parse("):parser.index("    static void checkStubDef")]
    source += """
    static void checkStubDef(String name, String method, StubDef stub) throws InvalidObjectException {
        if (stub == null || !REVIEWED.contains(name + "#" + method))
            throw new InvalidObjectException("Unknown stub");
    }

    private void checkPermission(String perm) {
        if (perm.contains("#") || !REVIEWED.contains(perm)) invalid = true;
    }

"""
    source += parser[parser.index("    private void checkRegex"):parser.index("    private static volatile")]
    source += parser[parser.index("    private void invalidLine"):]
    source = source.replace("App.ctx().getApplicationInfo().longVersionCode", "1009L")
    source = re.sub(r"^ +Log\.[id]\(.*?;\n", "", source, flags=re.M)
    # Only declarations. Exclude parcel, runtime and policy application methods.
    model = tree / "frameworks/base/core/java/com/android/internal/gmscompat"
    for name, start, end, digest in (
        ("GmsCompatConfig", "    public long version;", "    public void addFlag",
         "47fe64d36cb60943074cf4bf651e40e5e808330c91ab296e023f8708479bca04"),
        ("StubDef", "    public int type;", "    public static final int FIND_MODE",
         "13224fc796832ef0fcb330fb69aa375fd773202bdb1d0baceda1caad0e1aa0f5"),
        ("flags/GmsFlag", "    public String name;", "    // Gservices content",
         "5ee53a39a40d55b2d5d77b7d6f691f2b43631e41349f43f975b9b07c4750caa0")):
        raw = pin(model / (name + ".java"), digest).read_text()
        source += "\n" + raw[:raw.index("package ")] + "final class " + name.split("/")[-1] + " {\n"
        source += raw[raw.index(start):raw.index(end)] + "}\n"
    return source.replace("@Nullable", "").replace("    private volatile Class parcelListType;", "")


def build(frozen, stock, host, catalog, cache, tmp):
    opts = dict(cwd=tmp, check=True, timeout=90, env=dict(PATH="/usr/bin:/bin", HOME=str(tmp),
                TMPDIR=str(tmp), LC_ALL="C.UTF-8", JAVA_TOOL_OPTIONS="-Xmx384m -XX:ActiveProcessorCount=2"))
    holders = HERE.parent / "sdk-holder"
    h = runpy.run_path(str(pin(holders / "build.py",
                       "c58385183590b91104fd46a455f533aeefede3a015edd77f35475900ce599a16")))
    pre = frozen / "prebuilts"
    pins = runpy.run_path(str(pin(HERE.parent / "sdk-identity-trial/build.py",
                          "1592aa4899486039b3995246ad281f863f021ad540c75d7194c29db3114c345e")))["PINS"]
    sdk, aapt, align, r8 = [pin(pre / "sdk" / n, digest) for n, digest in pins.items()]
    verify = pin(HERE.parent / "config-candidate/check.py",
                 "b6263f5236b35b619f77b67f6d68ed1fd707bb803f137a52ec9ee56fe1a896c8")
    run([sys.executable, "-IB", verify, catalog, cache, pre / "sdk/tools/linux",
         pre / "jdk/jdk25/linux-x86/bin"], **opts)
    blob = pin(tmp / "holder.apk", h["APK"]).read_bytes()
    parser, names = replay(frozen, stock, host, tmp, opts)
    (tmp / PARSER).write_text(adapt(host / "overlay/tree", parser, names))
    jdk = pre / "jdk/jdk21/linux-x86/bin"
    cc = [jdk / "javac", "-proc:none", "--release", "17", "-sourcepath", ""]
    (tmp / "Smoke.java").write_text("package " + BASE + """;
final class Smoke {
    public static void main(String[] args) throws Exception {
        String result = Probe.test(java.nio.file.Files.readAllBytes(java.nio.file.Path.of("179")));
        if (!"PASS".equals(result)) throw new AssertionError(result);
    }
}
""")
    shims = [HERE.parent / "parser" / (n + ".java") for n in ("Build", "SparseArray", "ArrayMap", "ArraySet")]
    run([*cc, "-cp", sdk, "-d", "smoke", *shims, "Smoke.java", HERE / "Probe.java", PARSER], **opts)
    run([jdk / "java", "-cp", "smoke", BASE + ".Smoke"], **opts)
    print("Transformed parser passed the host snapshot and 6 rejection controls")
    holder = pin(holders / "PinnedHolder.java",
                 "bf3bfe9966869f305c49d4adedd1070deaea44eb0817681b4a3b5f6b64ec7c42")
    (tmp / holder.name).write_text(holder.read_text().replace(OLD, BASE))
    run_src = pin(holders / "Run.java",
                  "95bca40cb5d2bd2018cab028e33798c379aedc6832bf79dfab860c9cca125774").read_text()
    run_src = run_src[:run_src.index("            // Recognize")] + "            return Probe.test(data);\n" + \
        run_src[run_src.index("        } catch (SecurityException"):]
    (tmp / "Run.java").write_text(run_src.replace(OLD, BASE).replace("HOLDER_TRIAL", "PARSER_TRIAL")
                                   .replace("Offline holder", "Offline parser"))
    run([*cc, "-cp", sdk, "-d", "classes", "Run.java", holder.name, HERE / "Probe.java", PARSER], **opts)
    vm = [jdk / "java", "-cp", r8]
    run([*vm, "com.android.tools.r8.D8", "--release", "--min-api", "36", "--lib", sdk,
         "--output", "trial.zip", *sorted((tmp / "classes").rglob("*.class"))], **opts)
    run([*vm, "com.android.tools.r8.tracereferences.TraceReferences", "--check", "--lib", sdk,
         "--source", "trial.zip"], **opts)
    with ZipFile(tmp / "trial.zip") as z:
        check(z.namelist() == ["classes.dex"], "DEX inventory")
        dex = z.read("classes.dex")
    check(all(x in dex for x in (b"getVerifiedSigningInfo", b"GmsCompatConfigParser", b"parseStubDef"))
          and not any(x in dex for x in (b"ClassLoader", b"forName", b"Ljava/lang/reflect/", b"Landroid/util/Log;",
                                       b"startActivity", b"startService", b"Ljava/net/", b"Landroid/os/Binder;")),
          "unexpected DEX")
    (tmp / "AndroidManifest.xml").write_text(h["MANIFEST"].replace(OLD, BASE))
    run([aapt, "link", "-I", sdk, "--manifest", "AndroidManifest.xml", "-o", "raw.apk"], **opts)
    with ZipFile(tmp / "raw.apk", "a") as z:
        z.writestr(ZipInfo("classes.dex"), dex)
        z.writestr(ZipInfo("assets/holder.bin"), blob)
    run([align, "4", "raw.apk", "trial.apk"], **opts)
    run([align, "-c", "4", "trial.apk"], **opts)
    tree = run([aapt, "dump", "xmltree", "--file", "AndroidManifest.xml", "trial.apk"],
               capture_output=True, text=True, **opts).stdout
    check(re.findall(r"^ *E: ([^ ]+)", tree, re.M) == ["manifest", "uses-sdk", "application", "activity"]
          and f'package="{BASE}"' in tree and f'"{BASE}.Run"' in tree and "permission" not in tree.lower(),
          "manifest changed")
    with ZipFile(tmp / "trial.apk") as z:
        check(sorted(z.namelist()) == ["AndroidManifest.xml", "assets/holder.bin", "classes.dex", "resources.arsc"]
              and z.read("assets/holder.bin") == blob and z.read("classes.dex") == dex, "APK contents")
    return (tmp / "trial.apk").read_bytes()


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
        check(sha256(data).hexdigest() == "82ecc0fb32051ff7e7a0c7b140c2502527dd29797ab2008b02eeae5b288af796",
              "unsigned parser APK changed")
        print("Unsigned parser APK", sha256(data).hexdigest())
        with out.open("xb") as stream:
            stream.write(data)
