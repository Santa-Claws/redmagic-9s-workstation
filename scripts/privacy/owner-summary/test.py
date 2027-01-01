"""Replay the generated methods against a host fixture and check both preference layouts."""
import json
from pathlib import Path
from runpy import run_path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
overlay = run_path(str(HERE / "stage.py"))
read = overlay["base"]["read"]
ANDROID = "{http://schemas.android.com/apk/res/android}"


def check(ok):
    if not ok:
        raise ValueError("Review changed Settings layout or controller")


def check_layouts(settings, lib):
    app = ET.parse(settings / "res/xml/app_info_settings.xml")
    row, = app.findall(".//*[@" + ANDROID + "key='storage_settings']")
    check(row.tag == "Preference" and ANDROID + "layout" not in row.attrib and
          row.get("{http://schemas.android.com/apk/res-auto}controller") ==
          "com.android.settings.applications.appinfo.AppStoragePreferenceController")
    res = lib / "SettingsTheme/res"
    for layout, frame, expressive in [
        ("layout-v33/settingslib_preference", "layout-v33/settingslib_preference_frame", False),
        ("layout-v36/settingslib_expressive_preference",
         "layout/settingslib_expressive_preference_text_frame", True),
    ]:
        includes = ET.parse(res / (layout + ".xml")).iter("include")
        check("@layout/" + Path(frame).name in [item.get("layout") for item in includes])
        summary, = ET.parse(res / (frame + ".xml")).findall(
            ".//TextView[@" + ANDROID + "id='@android:id/summary']")
        attrs = {key.removeprefix(ANDROID): val for key, val in summary.attrib.items()}
        if expressive:
            check(attrs["style"] == "?expressivePreferenceTextFrameSummaryStyle")
            style = ET.parse(res / "values-v36/styles_preference_expressive.xml").find(
                "style[@name='ExpressivePreferenceTextFrameSummaryStyle']")
            attrs = {i.get("name").removeprefix("android:"): i.text for i in style} | attrs
        check(attrs["maxLines"] == "10" and attrs["layout_height"] == "wrap_content" and
              "ellipsize" not in attrs and "singleLine" not in attrs)


def method(source, signature):
    check(source.count(signature) == 1)
    start = source.index(signature)
    return source[start:source.index("\n    }", start) + 6]


def test(root, scratch):
    settings = root / "packages/apps/Settings"
    lib = root / "frameworks/base/packages/SettingsLib"
    check_layouts(settings, lib)
    utils = read(lib / "src/com/android/settingslib/applications/AppUtils.java",
                 "472f8494ccc7133b938160345f0bfc94eea7e4ae52b299a3862327d5f94fc5aa")
    with TemporaryDirectory(dir=scratch) as folder:
        work = Path(folder)
        out = work / "overlay"
        overlay["stage"](settings, out)
        source = (out / overlay["SCREEN"]).read_text()
        base = (settings / overlay["SCREEN"]).with_name("AppInfoPreferenceControllerBase.java").read_text()
        hint = ET.parse(out / overlay["STRINGS"]).find("string").text.replace(r"\n", "\n")
        methods = [method(source, key) for key in (
            "public void updateState(", "CharSequence getStorageSummary(",
            "public void onLoadFinished(", "protected Class<? extends SettingsPreferenceFragment>")]
        methods.append(method(base, "public void refreshUi()"))
        code = (HERE / "Replay.java.in").read_text().replace("@HINT@", json.dumps(hint))
        code = code.replace("@INSTALLED@", method(utils, "public static boolean isAppInstalled("))
        (work / "Replay.java").write_text(code.replace("@METHODS@", "\n    ".join(methods)))
        run([root / "prebuilts/jdk/jdk21/linux-x86/bin/java", "-Xmx128m", "-XX:-UsePerfData",
             "-Djava.awt.headless=true", "-Djava.io.tmpdir=" + folder, "-XX:ActiveProcessorCount=2",
             work / "Replay.java", root / "external/roboto-fonts/RobotoStatic-Regular.ttf"],
            check=True, timeout=60, cwd=work)
    print("PASS storage destination, refreshes, loader updates, package guards and summary layouts")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: test.py FROZEN_ANDROID_ROOT SCRATCH")
    test(*[Path(p).resolve() for p in sys.argv[1:]])
