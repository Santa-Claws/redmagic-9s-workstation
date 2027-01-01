"""Compile against the frozen packages, then exercise the helper with local stand-ins."""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PINS = {
    "packages/modules/Connectivity/framework/src/android/net/ConnectivityManager.java":
        "846f9ab64c4c6f270038a82f23fc6beb24111d4c2b73ecbdb86cebdc868a0e24",
    "packages/modules/Connectivity/service/src/com/android/server/ConnectivityService.java":
        "306c3feac721d618598324e54a4d55081594ac76ac82634a62e208814867855b",
    "prebuilts/sdk/36/module-lib/framework-connectivity.jar":
        "5150d35e3c56269bffd20e89724fb777fe9db8901488059d166938993e467aa3",
    "prebuilts/sdk/36/system/android.jar":
        "925a995836cdf386ef9a971c1c67b5d491a77bae9b0ae485773a898a03211e48",
    "prebuilts/sdk/current/androidx/m2repository/androidx/preference/preference/"
    "1.3.0-alpha01/preference-1.3.0-alpha01.aar":
        "72881d00299ebabd4243a1fc2b0dabd9ba08186eb4c5e098b7b33c108336f533",
}


def check(ok, label):
    if not ok:
        raise ValueError(label)


def platform_methods(cm, filename, digest, names):
    source = cm.with_name(filename).read_bytes()
    check(sha256(source).hexdigest() == digest, "review " + filename)
    text = source.decode()
    methods = []
    for name in names:
        start = text.index(f"public boolean {name}() {{")
        methods.append(text[start:text.index("\n    }", start) + 6])
    return "\n".join(methods)


def check_delta(v):
    # Synthetic inventories exercise the new comparison mode without opening an APK.
    row = v["ROW"] + v["KEY"] + '"tiro_vpn_settings"'
    trees = ["manifest", "app", row, "nubia"]
    before = (v["BASE"], trees)
    names = v["STRINGS"]
    archive = ({v["DEFINITION"]}, {v["DEFINITION"]}, {"classes.dex"})
    v["compare_tables"](before, (names, trees), True)
    v["compare_archives"](archive, archive, True)
    retained = names | v["RETAINED"]
    v["compare_tables"](before, (retained, trees), True, retained=True)
    v["compare_tables"]((names, trees), (retained, trees), retained=True, previous_routes=True)
    prefix = retained | v["PREFIXES"]
    v["compare_tables"]((retained, trees), (prefix, trees), previous_retained=True, prefixes=True)
    v["compare_tables"]((names, trees), (prefix, trees), previous_routes=True, retained=True, prefixes=True)
    v["compare_tables"](before, (prefix, trees), True, retained=True, prefixes=True)
    hints = prefix | v["HINTS"]
    v["compare_tables"]((prefix, trees), (hints, trees), previous_prefixes=True, hints=True)
    v["compare_tables"]((retained, trees), (hints, trees), previous_retained=True, prefixes=True, hints=True)
    covered = hints | v["COVERAGE"]
    v["compare_tables"]((hints, trees), (covered, trees), previous_hints=True, coverage=True)
    v["compare_tables"]((prefix, trees), (covered, trees), previous_prefixes=True, hints=True, coverage=True)
    v["compare_tables"](before, (covered, trees), True, retained=True, prefixes=True,
                        hints=True, coverage=True)
    for old, new, rows, enabled in [
        (hints, covered - {min(v["COVERAGE"])}, trees, True),
        (hints, covered | {"string/unrelated"}, trees, True),
        (hints, covered, ["changed", *trees[1:]], True),
        (hints, covered, trees, False),
        (prefix, covered, trees, True),
        (covered, covered, trees, True),
    ]:
        try:
            v["compare_tables"]((old, trees), (new, rows), previous_hints=True, coverage=enabled)
        except ValueError:
            continue
        raise ValueError("unexpected coverage delta accepted")
    refs, classes = archive[0] | v["CHECKER_REFS"], archive[1] | v["CHECKER"]
    payload = archive[2]
    v["compare_archives"](archive, (refs, classes, payload), True, coverage=True)
    for candidate in [
        (refs - {min(v["CHECKER_REFS"])}, classes, payload),
        (refs, classes - {min(v["CHECKER"])}, payload),
        (refs | {b"extra"}, classes, payload),
        (refs, classes | {b"extra"}, payload),
        (refs, classes, payload | {"other"}),
    ]:
        try:
            v["compare_archives"](archive, candidate, True, coverage=True)
        except ValueError:
            continue
        raise ValueError("unexpected checker APK accepted")
    for old, new, rows, enabled in [
        (prefix, hints - {min(v["HINTS"])}, trees, True),
        (prefix, hints | {"string/new"}, trees, True),
        (prefix, hints, ["changed", *trees[1:]], True),
        (prefix, hints, trees, False),
        (retained, retained | v["HINTS"], trees, True),
        (hints, hints, trees, True),
    ]:
        try:
            v["compare_tables"]((old, trees), (new, rows), previous_prefixes=True, hints=enabled)
        except ValueError:
            continue
        raise ValueError("unexpected hints delta accepted")
    for old, new, rows, options in [
        (names, prefix, trees, {}),
        (retained, prefix - {min(v["PREFIXES"])}, trees, {}),
        (retained, prefix | {"string/unrelated"}, trees, {}),
        (retained, prefix, ["changed", *trees[1:]], {}),
        (retained, prefix, trees, {"retained": True}),
        (prefix, prefix, trees, {}),
    ]:
        try:
            v["compare_tables"]((old, trees), (new, rows), previous_retained=True, prefixes=True, **options)
        except ValueError:
            continue
        raise ValueError("unexpected prefix delta accepted")
    for old, new, rows in [
        (names, retained - {min(v["RETAINED"])}, trees),
        (names, retained | {"string/new"}, trees),
        (names | v["RETAINED"], retained, trees),
        (names, retained, [*trees[:3], "other"]),
        (v["BASE"], retained, trees),
        (names, names, trees),
    ]:
        try:
            v["compare_tables"]((old, trees), (new, rows), retained=True, previous_routes=True)
        except ValueError:
            continue
        raise ValueError("unexpected saved policy delta accepted")
    for method, old, changed in [
        ("compare_tables", before, (names | {"string/other"}, trees)),
        ("compare_tables", before, (names - v["ROUTES"], trees)),
        ("compare_tables", before, (names, ["changed", *trees[1:]])),
        ("compare_archives", archive, (archive[0] | {b"extra"}, *archive[1:])),
    ]:
        try:
            v[method](old, changed, True)
        except ValueError:
            continue
        raise ValueError("accepted unexpected APK delta")


def policy_replay(tree, tmp, stock, candidate):
    policy = tree / "frameworks/base/core/java/android/net/NetworkPolicyManager.java"
    check(sha256(policy.read_bytes()).hexdigest() ==
          "fdcf908dbf7caf3ce64c63d32a547e2086229b702eaa9260a32b60818db8c0fa", "policy constants")
    model = (HERE / "PolicyFixture.java.in").read_text().replace(
        "// CONSTANTS", "".join(policy.read_text().splitlines(keepends=True)[79:113]))
    for marker, source in [("// STOCK", stock), ("// CANDIDATE", candidate)]:
        methods = []
        for name in ("void updatePrefs()", "public void onAllowlistStatusChanged(",
                     "public void onDenylistStatusChanged("):
            start = source.index("    " + name)
            methods.append(source[start:source.index("\n    }", start) + 6])
        first = "getAppRestrictBackground()" if marker == "// STOCK" else "getUnrestrictData()"
        methods.append(source[source.index("    private boolean " + first):
                              source.index("    private boolean hasInternetPermission()")])
        model = model.replace(marker, "\n".join(methods))
    fixture = tmp / "PolicyFixture.java"
    fixture.write_text(model)
    subprocess.run(["javac", "-proc:none", "--release", "17", "-d", tmp, fixture],
                   cwd=tmp, check=True, timeout=30)
    subprocess.run(["java", "-cp", tmp, "PolicyFixture"], cwd=tmp, check=True, timeout=15)


def run(tree, tmp):
    for path, digest in PINS.items():
        check(sha256((tree / path).read_bytes()).hexdigest() == digest, "review " + path)
    cm, cs, connectivity, sdk, aar = [tree / name for name in PINS]
    check("registerDefaultNetworkCallbackForUid(int uid," in cm.read_text()
          and "if (asUid != Process.INVALID_UID) {\n            enforceSettingsPermission();"
          in cs.read_text(), "UID callback permission")
    check("public static final int BLOCKED_REASON_LOCKDOWN_VPN = 1 << 4;" in cm.read_text()
          and "callback.onBlockedStatusChanged(network, message.arg1);" in cm.read_text()
          and "? reasons | BLOCKED_REASON_LOCKDOWN_VPN" in cs.read_text()
          and "isUidBlockedByVpn(nri.mAsUid, oldBlockedUidRanges)" in cs.read_text(),
          "target UID lockdown callback")
    manifest = (tree / "packages/apps/Settings/AndroidManifest.xml").read_text()
    for perm in ("ACCESS_NETWORK_STATE", "NETWORK_SETTINGS"):
        check(f'android:name="android.permission.{perm}"' in manifest, "manifest " + perm)

    nubia = runpy.run_path(str(HERE.parents[2] / "modules/nubia-settings/stage.py"))
    link = runpy.run_path(str(HERE.parent / "tailscale-link/stage.py"))
    own = runpy.run_path(str(HERE / "stage.py"))
    base, ts = tmp / "base", tmp / "ts"
    nubia["stage"](tree / "packages/apps/Settings", tree / "device/nubia/sm8650-common/parts", base)
    link["stage"](base, ts)
    xml, usage = own["XML"], own["USAGE"]
    for source in (base, ts):
        out = tmp / ("overlay-" + source.name)
        own["stage"](source, out)
        check({p.relative_to(out) for p in out.rglob("*") if p.is_file()}
              == {xml, usage, own["HELPER"], own["STRINGS"]}, "unexpected output")
        raw = (out / xml).read_text()
        check(raw.replace(own["ROW"], "") == (source / xml).read_text(), "other XML changed")
        check(raw.index("tiro_default_network") < raw.index("tiro_vpn_settings"), "row order")
        a, s = "{http://schemas.android.com/apk/res/android}", "{http://schemas.android.com/apk/res-auto}"
        [row] = [r for r in ET.fromstring(raw).iter("Preference") if r.get(a+"key") == "tiro_default_network"]
        check(row.get(a+"title") == "@string/tiro_default_title" and not len(row)
              and not row.get(a+"fragment") and row.get(a+"selectable") == row.get(a+"persistent")
              == row.get(s+"isPreferenceVisible") == row.get(s+"searchable") == "false", "unsafe row")
        code = (out / usage).read_text()
        check(code.index("public void onResume()") < code.index(own["START"])
              < code.index("        updatePrefs();", code.index("public void onResume()"))
              < code.index("public void onPause()") < code.index(own["STOP"])
              < code.index("super.onPause();"), "lifecycle")
        check("mRestrictAll.setChecked(!restrictAll);" + own["UPDATE"] in code, "policy refresh")
        for name in ("START", "STOP", "FIELD", "UPDATE"):
            check(code.count(own[name]) == 1, name)
            code = code.replace(own[name], "")
        original = (source / usage).read_text()
        policy_replay(tree, tmp, original, code)
        for old, new in own["policy_changes"](original):
            check(code.count(new) == 1, "policy insertion")
            code = code.replace(new, old)
        check(code == original, "unrelated changes")
        for name in (xml, usage):
            path = source / name
            before = path.read_bytes()
            path.write_bytes(before + b" ")
            try:
                own["stage"](source, tmp / "changed")
            except ValueError as error:
                check(str(error) == "review changed input", "drift refusal")
            else:
                raise ValueError("missed source drift")
            path.write_bytes(before)

    jar = tmp / "preference.jar"
    with ZipFile(aar) as archive:
        jar.write_bytes(archive.read("classes.jar"))
    names = sorted(n.attrib["name"] for n in ET.parse(out / own["STRINGS"]).iter("string") if n.text)
    verifier = runpy.run_path(str(HERE / "verify_apk.py"))
    check_delta(verifier)
    check(len(set(names)) == len(names) == 25 and
          {"string/" + key for key in names} == verifier["STRINGS"] | verifier["PREFIXES"]
          | verifier["HINTS"] | verifier["COVERAGE"], "string table")
    r = tmp / "R.java"
    r.write_text("package com.android.settings; public class R { public static class string {"
                 + "".join(f"public static final int {n}={i};" for i, n in enumerate(names, 1)) + "}}")
    helper = out / own["HELPER"]
    javac = ["javac", "-proc:none", "--release", "17", "-Xlint:-classfile"]
    subprocess.run(javac + ["-cp", os.pathsep.join(map(str, [connectivity, sdk, jar])),
                            "-d", tmp / "real", helper, r], cwd=tmp, check=True, timeout=30)
    src = helper.read_text()
    fixture = tmp / "Fixture.java"
    model = (HERE / "Fixture.java.in").read_text()
    model = model.replace("// REAL_STRINGS", "\n".join(
        "case R.string.%s: return String.format(%s, args);" %
        (n.attrib["name"], json.dumps(n.text.replace("\\n", "\n")))
        for n in ET.parse(out / own["STRINGS"]).iter("string")))
    model = model.replace("// ROUTE_METHODS", platform_methods(cm, "RouteInfo.java",
        "b0af1a0789e86101376475616ebe1dae241e1c703d06a22f0ebe2be255992356",
        ["isDefaultRoute", "isIPv4Default", "isIPv6Default"]))
    model = model.replace("// LINK_METHODS", platform_methods(cm, "LinkProperties.java",
        "cc5aaa979101d3d4c014bf0059e1ac3689c837f1e89e0b39c08c6b08715e8cb2",
        ["hasIpv4DefaultRoute", "hasIpv6DefaultRoute"]))
    fixture.write_text(model + "\n" + src[src.index("final class TiroDefault"):])
    subprocess.run(javac + ["-cp", tmp, "-d", tmp, fixture, r], cwd=tmp, check=True, timeout=30)
    subprocess.run(["java", "-cp", tmp, "Fixture"], cwd=tmp, check=True, timeout=15)
    print("Two layouts, four drift controls and pinned Android 36 module SDK compile passed")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: test.py ANDROID_SOURCE_ROOT")
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(sys.argv[1]).resolve(strict=True), Path(tmp))
