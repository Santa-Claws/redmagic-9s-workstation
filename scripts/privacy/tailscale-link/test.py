"""Host-only Android 36 compilation and Tailscale preference callback replay."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
A = "{http://schemas.android.com/apk/res/android}"
S = "{http://schemas.android.com/apk/res-auto}"


def check(condition, label):
    if not condition:
        raise ValueError(label)


def check_picker(tree, tailscale):
    # These exact source snapshots underpin the text. No network access or Kotlin execution.
    def source(path, digest):
        data = path.read_bytes()
        check(sha256(data).hexdigest() == digest, f"review picker guidance for changed {path.name}")
        return " ".join(data.decode().split())

    ipn = tailscale / "android/src/main/java/com/tailscale/ipn"
    view = source(ipn / "ui/view/SplitTunnelAppPickerView.kt",
                  "995d5bb5b747813a3a0a9b58727260d0e6a21d90b8eafed53d817ab7b17e9a4c")
    model = source(ipn / "ui/viewModel/SplitTunnelAppPickerViewModel.kt",
                   "19bde318716f62594a14806e11b6e0cf1be645454013b52bce17fcb34f9bbf9e")
    app = source(ipn / "App.kt", "06b17ba04758f6bc8a4d80c7882353e29371d294d3e2011d30171ff2ece83588")
    service = source(ipn / "IPNService.kt", "8a08b78aff0482e346386c9a3628ca037bde6e5447448bca1599648260dcd02a")
    framework = tree / "frameworks/base"
    builder = source(framework / "core/java/android/net/VpnService.java",
                     "7fe08025fdffa034f436e1687fba73e8cbae6be1b270b208f3178ff602661546")
    vpn = source(framework / "services/core/java/com/android/server/connectivity/Vpn.java",
                 "4514d2e68cb0e3b02e72ee9ea64a6ffd2c66f245b1e4025f76b7f7448b6c1437")
    check("if (allowSelected) R.string.count_included_apps else R.string.count_excluded_apps" in view,
          "picker direction")
    check(model.index("delay(500)") < model.index("App.get().updateUserSelectedPackages(selectedPackageNames.value)"),
          "save delay")
    check("putStringSet(SELECTED_APPS_KEY, setOf())" in app, "mode reset")
    check("if (allowPackages) { if (packagesList.isEmpty()) { emptyList()" in service
          and "if (allowPackages) { for (packageName in packagesList)" in service
          and "allowApp(b, packageName)" in service and "disallowApp(b, packageName)" in service,
          "VPN membership")
    check("mConfig.allowedApplications = new ArrayList<String>();" in builder
          and "if (allowedApplications != null)" in vpn and "else if (disallowedApplications != null)" in vpn
          and "Add all UIDs for the user. ranges.add(createUidRangeForUser(userId));" in vpn,
          "VPN default")
    print("Pinned Tailscale picker and Lineage VPN source checks passed")


def run(tree, tmp):
    nubia = runpy.run_path(str(HERE.parents[2] / "modules/nubia-settings/stage.py"))
    link = runpy.run_path(str(HERE / "stage.py"))
    base, out = tmp / "base", tmp / "overlay"
    nubia["stage"](tree / "packages/apps/Settings", tree / "device/nubia/sm8650-common/parts", base)
    link["stage"](base, out)
    xml, usage = link["XML"], link["USAGE"]
    check({f.relative_to(out) for f in out.rglob("*") if f.is_file()}
          == {xml, usage, link["STRINGS"], link["HELPER"]}, "unexpected overlay")
    rows = list(ET.parse(out / xml).iter("com.android.settingslib.RestrictedPreference"))
    [row] = [r for r in rows if r.get(A+"key") == "tiro_tailscale_settings"]
    check(row.get(A+"title") == "@string/tiro_ts_title" and row.get(A+"summary") == "@string/tiro_ts_summary"
          and row.get(A+"persistent") == row.get(S+"isPreferenceVisible") == row.get(S+"searchable") == "false"
          and row.get(S+"userRestriction") == "no_config_vpn" and not len(row)
          and not row.get(A+"fragment"), "unsafe row")
    check((out / xml).read_text().replace(link["ROW"], "") == (base / xml).read_text(), "other XML changed")
    bind = ('            TiroTailscale.bind(getActivity(), findPreference("tiro_tailscale_settings"),\n'
            '                    mAppItem.key, hasInternetPermission);\n')
    src = (out / usage).read_text()
    check(src.count(bind) == 1 and src.replace(bind, "") == (base / usage).read_text(), "binding")
    for name in (xml, usage):
        path = base / name
        old = path.read_bytes()
        path.write_bytes(old + b" ")
        try:
            link["stage"](base, tmp / "changed")
        except ValueError as err:
            check("review changed input" in str(err), "wrong refusal")
        else:
            raise ValueError("accepted drift")
        path.write_bytes(old)

    sdk = tree / "prebuilts/sdk"
    android = sdk / "36/system/android.jar"
    pref = sdk / "current/androidx/m2repository/androidx/preference/preference/1.3.0-alpha01/preference-1.3.0-alpha01.aar"
    check(sha256(android.read_bytes()).hexdigest() == "925a995836cdf386ef9a971c1c67b5d491a77bae9b0ae485773a898a03211e48", "SDK")
    check(sha256(pref.read_bytes()).hexdigest() == "72881d00299ebabd4243a1fc2b0dabd9ba08186eb4c5e098b7b33c108336f533", "AndroidX")
    jar = tmp / "preference.jar"
    with zipfile.ZipFile(pref) as archive:
        jar.write_bytes(archive.read("classes.jar"))
    names = sorted(n.attrib["name"] for n in ET.parse(out / link["STRINGS"]).iter("string") if n.text)
    check(names == ["tiro_ts_missing", "tiro_ts_summary", "tiro_ts_title"], "resources")
    summary = ET.parse(out / link["STRINGS"]).findtext("./string[@name='tiro_ts_summary']")
    title, include, exclude, warning = summary.split(r"\n")
    check(title == "App split tunneling" and include == "Included apps · Check to use Tailscale."
          and exclude == "Excluded apps · Check to bypass it." and "empty Included list" in warning
          and "Wait a second" in warning and "verify routes" in warning, "picker instructions")
    r = tmp / "R.java"
    r.write_text("package com.android.settings; public class R { public static class string {"
                 + "".join(f"public static int {n}={i};" for i, n in enumerate(names, 1)) + "}}")
    helper = out / link["HELPER"]
    javac = ["javac", "-proc:none", "--release", "17", "-Xlint:-classfile"]
    subprocess.run(javac + ["-cp", os.pathsep.join(map(str, [android, jar])), "-d", tmp / "real",
                            helper, r], cwd=tmp, check=True, timeout=30)
    # Same helper body, simple host stand-ins in place of Android imports.
    full = helper.read_text()
    check(full == (HERE / "TiroTailscale.java").read_text(), "unexpected staged helper")
    fixture = tmp / "Fixture.java"
    fixture.write_text((HERE / "Fixture.java.in").read_text() + "\n" + full[full.index("final class TiroTailscale {"):])
    subprocess.run(javac + ["-cp", tmp, "-d", tmp, fixture, r], cwd=tmp, check=True, timeout=30)
    subprocess.run(["java", "-cp", tmp, "Fixture"], cwd=tmp, check=True, timeout=15)
    print("Frozen Nubia overlay, two drift controls and Android 36 system SDK compile passed")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit("usage: python3 test.py ANDROID_SOURCE_ROOT [TAILSCALE_ANDROID_ROOT]")
    if len(sys.argv) == 3:
        check_picker(Path(sys.argv[1]), Path(sys.argv[2]))
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(sys.argv[1]).resolve(strict=True), Path(tmp))
