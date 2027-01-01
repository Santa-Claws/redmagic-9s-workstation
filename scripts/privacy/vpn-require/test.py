"""Exercise the disabled optional action on a host. No device or network access."""
from hashlib import sha256
from pathlib import Path
import os
import runpy
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
stage = runpy.run_path(str(HERE / "stage.py"))


def check(ok, why):
    if not ok:
        raise ValueError(why)


def verify(path, pin):
    check(sha256(path.read_bytes()).hexdigest() == pin, "unexpected " + path.name)
    return path


def integration(base, output):
    stage["stage"](base, output)
    xml, usage = stage["XML"], stage["USAGE"]
    check({p.relative_to(output) for p in output.rglob("*") if p.is_file()}
          == {usage, xml, stage["HELPER"], stage["STRINGS"]}, "file set")
    data = (output / xml).read_text()
    check(data.replace(stage["ROW"], "") == (base / xml).read_text(), "XML mismatch")
    a, s = "{http://schemas.android.com/apk/res/android}", "{http://schemas.android.com/apk/res-auto}"
    [row] = [r for r in ET.fromstring(data).iter("Preference") if r.get(a+"key") == "tiro_require_vpn"]
    check(row.get(a+"persistent") == row.get(s+"searchable")
          == row.get(s+"isPreferenceVisible") == "false", "row defaults")
    src = (output / usage).read_text()
    check(src.index("public void onResume()") < src.index(stage["START"])
          < src.index("public void onPause()") < src.index(stage["STOP"])
          < src.index("super.onPause();"), "lifecycle")
    for key in ("START", "STOP", "FIELD", "REFRESH"):
        check(src.count(stage[key]) == 1, "insertion " + key)
        src = src.replace(stage[key], "")
    check(src == (base / usage).read_text(), "unrelated changes")
    try:
        stage["stage"](output, output.parent / "again")
    except ValueError:
        pass
    else:
        raise ValueError("unexpected input accepted")


def replay(tree, helper):
    pins = runpy.run_path(str(HERE.parent / "routing-lifecycle/test.py"))["PINS"]

    def extract(name):
        [file] = [k for k in pins if Path(k).stem == name]
        lines = verify(tree / file, pins[file]).read_text().splitlines(keepends=True)
        return lambda start, end: "".join(lines[start-1:end])

    service = extract("NetworkPolicyManagerService")
    code = service(3373, 3393) + service(3419, 3421) + service(3439, 3450) + "}\n" + service(3489, 3494) + "}\n"
    body = helper[helper.index("final class TiroRequireVpn"):]
    check(body.count("service.addUidPolicy(uid, POLICY_LOCKDOWN_VPN);") == 1
          and "removeUidPolicy" not in body and "setUidPolicy" not in body, "review policy writes")
    body = body.replace("byte[] TRIAL_PIN = {};", "byte[] TRIAL_PIN = Fixture.pin;")
    return ((HERE / "Fixture.java.in").read_text()
            .replace("@@CONSTANTS@@", extract("NetworkPolicyManager")(80, 113))
            .replace("@@FIELD@@", stage["FIELD"])
            .replace("@@POLICY@@", code).replace("@@HELPER@@", "static " + body))


def main(tmp, tree, out, *overlay):
    def run(*args):
        subprocess.run(args, cwd=tmp, check=True, timeout=45)

    for i, base in enumerate([tree / "packages/apps/Settings", *overlay]):
        integration(base, tmp / str(i))
    sdk = tree / "prebuilts/sdk"
    public = verify(sdk / "36/public/android.jar",
                    "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    system = verify(sdk / "36/system/android.jar",
                    "925a995836cdf386ef9a971c1c67b5d491a77bae9b0ae485773a898a03211e48")
    framework = verify(out / "soong/.intermediates/frameworks/base/framework-minus-apex/"
                       "android_common/combined/framework.jar",
                       "91ae1932bcec845c8d2548c41a7ff56282acb1560b5406dcc81d50e551fdc1f4")
    aar = verify(sdk / "current/androidx/m2repository/androidx/preference/preference/"
                 "1.3.0-alpha01/preference-1.3.0-alpha01.aar",
                 "72881d00299ebabd4243a1fc2b0dabd9ba08186eb4c5e098b7b33c108336f533")
    jar = tmp / "pref.jar"
    with ZipFile(aar) as archive:
        jar.write_bytes(archive.read("classes.jar"))
    (tmp / "AndroidManifest.xml").write_text(
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.android.settings">'
        '<application android:hasCode="false"/></manifest>')
    run("aapt2", "compile", Path("0") / stage["STRINGS"], "-o", "res.zip")
    run("aapt2", "link", "-I", public, "--manifest", "AndroidManifest.xml",
        "--java", "generated", "res.zip", "-o", "check.apk")
    r = "generated/com/android/settings/R.java"
    javac = ["javac", "-J-Xmx550m", "-proc:none", "--release", "17", "-Xlint:-classfile"]
    helper = tmp / "0" / stage["HELPER"]
    run(*javac, "-cp", os.pathsep.join(map(str, [jar, framework, system])), "-d", "real", helper, r)
    print("PASS stock insertion, strings, framework and AndroidX helper compilation", flush=True)
    src = replay(tree, helper.read_text())
    for name in ["org.redmagicworkstation.routecheck", "org.example.neutral"]:
        (tmp / "Fixture.java").write_text(src.replace("org.redmagicworkstation.routecheck", name))
        run(*javac, "-cp", ".", "-d", "classes", "Fixture.java", r)
        for args in ([], ["synthetic"]):
            run("java", "-Xmx128m", "-cp", "classes", "Fixture", *args)


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit("usage: test.py TREE STOCK_OUT [DEFAULT_NETWORK_OVERLAY]")
    with tempfile.TemporaryDirectory() as work:
        main(Path(work), *(Path(a).resolve(strict=True) for a in sys.argv[1:]))
