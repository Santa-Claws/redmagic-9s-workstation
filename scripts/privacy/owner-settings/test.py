"""Offline checks. No installed applications or runtime grants are inspected."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

root = Path(sys.argv[1]).resolve()
here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("owner_stage", here / "stage.py")
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)


def require(condition, label):
    if not condition:
        raise ValueError(label)


def check_api():
    pc = root / "packages/modules/Permission/PermissionController"
    pkg = pc / "src/com/android/permissioncontroller/permission"
    action = "android.intent.action.MANAGE_APP_PERMISSION"
    key = "{http://schemas.android.com/apk/res/android}name"
    require(any(n.get(key) == action for n in ET.parse(pc / "AndroidManifest.xml").iter("action")),
            "PermissionController manifest")
    ui = (pkg / "ui/ManagePermissionsActivity.java").read_text()
    section = ui.split("case Intent.ACTION_MANAGE_APP_PERMISSION: {", 1)[1].split(
        "case Intent.ACTION_MANAGE_APP_PERMISSIONS:", 1)[0]
    for token in ("Intent.EXTRA_PACKAGE_NAME", "Intent.EXTRA_PERMISSION_GROUP_NAME",
                  "Intent.EXTRA_USER", "AppPermissionFragmentCompat.createArgs"):
        require(token in section, token)
    source = (pkg / "utils/PermissionMapping.kt").read_text()
    for name, group in [("READ_CONTACTS", "CONTACTS"), ("WRITE_CONTACTS", "CONTACTS"),
                        ("READ_MEDIA_IMAGES", "READ_MEDIA_VISUAL"),
                        ("READ_MEDIA_VIDEO", "READ_MEDIA_VISUAL"),
                        ("ACCESS_MEDIA_LOCATION", "READ_MEDIA_VISUAL"),
                        ("READ_MEDIA_VISUAL_USER_SELECTED", "READ_MEDIA_VISUAL")]:
        require(f"Manifest.permission.{name}] = Manifest.permission_group.{group}" in
                " ".join(source.split()), name)


    screen = (pkg / "ui/handheld/v36/AppPermissionFragment.java").read_text()
    widget = screen.split("mSelectButton.setExtraWidgetOnClickListener((v) -> {", 1)[1].split(
        "mSelectButton.setExtraWidgetOnClickListener(null)", 1)[0]
    layout = ET.parse(pc / "res/xml-v35/app_permission.xml")
    row = layout.find(".//*[@{http://schemas.android.com/apk/res/android}key="
                      "'app_permission_select_photos_radio_button']")
    require(row is not None and row.get("{http://schemas.android.com/apk/res-auto}extraWidgetIcon")
            == "@drawable/ic_edit" and "isButtonChecked(states, ButtonType.SELECT_PHOTOS)" in widget
            and "mViewModel.openPhotoPicker(this)" in widget, "conditional edit icon")
    model = (pkg / "ui/model/AppPermissionViewModel.kt").read_text()
    option = model.split("private fun shouldShowPhotoPickerPromptForApp(", 1)[1].split("\n    }", 1)[0]
    for token in ("!isPhotoPickerPromptEnabled()", "targetSdkVersion < Build.VERSION_CODES.TIRAMISU",
                  "targetSdkVersion >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE",
                  "return !userSelectedPerm.isImplicit"):
        require(token in option, token)
    accounts = (root / "frameworks/base/services/core/java/com/android/server/accounts/"
                "AccountManagerService.java").read_text()
    require("checkReadContactsPermission(packageName, accounts.userId) && "
            "accountTypeManagesContacts(account.type, accounts.userId)" in " ".join(accounts.split())
            and "Manifest.permission.WRITE_CONTACTS" in accounts.split(
                "private boolean accountTypeManagesContacts(", 1)[1].split("\n    }", 1)[0],
            "contact account visibility heuristic")


def compile_client(tmp, output):
    sdk = root / "prebuilts/sdk"
    android = sdk / "36/system/android.jar"
    pref = sdk / ("current/androidx/m2repository/androidx/preference/preference/"
                  "1.3.0-alpha01/preference-1.3.0-alpha01.aar")
    import hashlib
    for file, pin in [(android, "925a995836cdf386ef9a971c1c67b5d491a77bae9b0ae485773a898a03211e48"),
                      (pref, "72881d00299ebabd4243a1fc2b0dabd9ba08186eb4c5e098b7b33c108336f533")]:
        require(hashlib.sha256(file.read_bytes()).hexdigest() == pin, file.name)
    jar = tmp / "preference.jar"
    with zipfile.ZipFile(pref) as archive:
        jar.write_bytes(archive.read("classes.jar"))
    names = {n.attrib["name"] for n in ET.parse(output / stage.STRINGS).iter("string")}
    r = tmp / "R.java"
    r.write_text("package com.android.settings; public final class R { public static class string {"
                 + "".join(f"public static int {n}={i};" for i, n in enumerate(sorted(names), 1)) + "}}")
    classes = tmp / "classes"
    fixture = tmp / "FilesFixture.java"
    apps = root / "packages/apps/Settings/src/com/android/settings/applications"
    stock = (apps / "AppStateAppOpsBridge.java").read_text()
    offset = stock.index("        public boolean isPermissible() {")
    end = "\n        }"
    fallback = stock[offset:stock.index(end, offset) + len(end)]
    bridge = (apps / "AppStateManageExternalStorageBridge.java").read_text()
    require("ps.appOpMode = mAppOpsManager.unsafeCheckOpNoThrow(APP_OP_STR, uid, pkg);" in bridge
            and "APP_OP_STR = AppOpsManager.OPSTR_MANAGE_EXTERNAL_STORAGE;" in bridge,
            "stock app op")
    api = (root / "frameworks/base/core/java/android/app/AppOpsManager.java").read_text()
    for method in ("unsafeCheckOpNoThrow", "checkOpNoThrow"):
        require(f"public int {method}(@NonNull String op, int uid, @NonNull String packageName) {{"
                "\n        return checkOpNoThrow(strOpToOp(op), uid, packageName);" in api,
                "API 36 delegation")
    source = (output / stage.BASE / "OwnerPrivacy.java").read_text()
    methods = source[source.index("    static void refresh("):source.index("        row.setOnPreferenceClickListener(pref ->")]
    fixture.write_text((here / "FilesFixture.java.in").read_text()
                       .replace("@@METHODS@@", methods).replace("@@STOCK@@", fallback))
    provider = root / "packages/providers/MediaProvider/src/com/android/providers/media/util/PermissionUtils.java"
    raw = stage.checked(provider, "748047aef70b42a8a92a03ecb32f71dff852fe64a2cc66ac6764f959246db7fd")
    start = raw.index("    public static boolean checkPermissionAccessMediaLocation(")
    compat = raw.index("    private static boolean checkPermissionAccessMediaCompatGrant(", start)
    end = "\n    }"
    predicates = raw[start:raw.index(end, compat) + len(end)]
    location = tmp / "LocationFixture.java"
    location.write_text((here / "LocationFixture.java.in").read_text()
                        .replace("@@PREDICATES@@", predicates))
    base = output / stage.BASE
    subprocess.run(["javac", "-proc:none", "--release", "17", "-classpath",
                    os.pathsep.join(map(str, [android, jar])), "-d", classes, r,
                    base / "OwnerPrivacy.java", base / "OwnerGrantSummary.java",
                    here / "HostTest.java", here / "ContactTest.java", fixture, location], check=True)
    subprocess.run(["java", "-cp", classes, "com.android.settings.applications.appinfo.ContactTest"],
                   check=True, timeout=15)
    subprocess.run(["java", "-cp", classes, "com.android.settings.applications.appinfo.LocationFixture"],
                   check=True, timeout=15)
    subprocess.run(["java", "-cp", classes, "com.android.settings.applications.appinfo.FilesFixture"],
                   check=True, timeout=15)
    subprocess.run(["java", "-cp", classes, "com.android.settings.applications.appinfo.HostTest"],
                   check=True)


def callback_test(tmp, fragment, controller):
    def section(source, start, end):
        require(source.count(start) == 1, "unique callback source")
        offset = source.index(start)
        return source[offset:source.index(end, offset) + len(end)]

    refresh = section(fragment, "    void refreshOwnerPrivacyForUid(", "\n    }")
    callback = section(controller, "            uid -> {", "\n            };")
    fixture = (here / "UpdateFixture.java.in").read_text()
    dest = tmp / "UpdateFixture.java"
    dest.write_text(fixture.replace("@@CALLBACK@@", callback).replace("@@REFRESH@@", refresh))
    subprocess.run(["javac", "-proc:none", "--release", "17", "-d", tmp, dest],
                   check=True, timeout=30)
    subprocess.run(["java", "-cp", tmp, "UpdateFixture"], check=True, timeout=15)


def run(tmp):
    settings = root / "packages/apps/Settings"
    out = tmp / "overlay"
    stage.stage(settings, out)
    fragment = (out / stage.FRAGMENT).read_text()
    controller = (out / stage.CONTROLLER).read_text()
    require(fragment.count("OwnerPrivacy.refresh(") == 2, "entry and change hooks")
    require(controller.count("mParent.refreshOwnerPrivacyForUid(uid)") == 1
            and controller.count("updateState(mPreference);") == 1
            and controller.count("addOnPermissionsChangeListener(") == 1
            and controller.count("removeOnPermissionsChangeListener(") == 1, "one listener")
    manager = root / "frameworks/base/core/java/android/permission/PermissionManager.java"
    require("new OnPermissionsChangeListenerDelegate(listener, Looper.getMainLooper());"
            in manager.read_text(), "permission change dispatch")
    callback_test(tmp, fragment, controller)
    selected = ET.parse(out / stage.STRINGS).find("string[@name='tiro_owner_selected']")
    require(selected is not None and selected.text == "Selected media permission granted",
            "do not promise that the platform offers reselection")
    warning = ET.parse(out / stage.STRINGS).find("string[@name='tiro_owner_media_location']")
    require(warning is not None and warning.text ==
            "%1$s. Location tags in library photos and videos may be visible.",
            "preserve original grant text and avoid implying guaranteed location access")
    write = ET.parse(out / stage.STRINGS).find("string[@name='tiro_owner_contact_write']")
    require(write is not None and write.text ==
            "%1$s. Allowing Contacts may let this app edit or delete contacts.",
            "report current access separately from a possible future write grant")
    resources = ET.parse(out / stage.STRINGS)
    require(resources.findtext("string[@name='tiro_owner_contact_accounts']") ==
            r"%1$s\nRead access may reveal accounts linked to contacts.", "conditional account risk")
    require(resources.findtext("string[@name='tiro_owner_review_selection']") ==
            r"%1$s\nIf limited access is checked, look for the pencil to review items. "
            "Switching modes may change access immediately.", "conditional selection guidance")
    layout = ET.parse(out / stage.LAYOUT)
    keys = [n.get("{http://schemas.android.com/apk/res/android}key") for n in layout.getroot()]
    offset = keys.index("permission_settings") + 1
    require(keys[offset:offset+3] == ["tiro_owner_contacts", "tiro_owner_media",
                                      "tiro_owner_all_files"], "row order")
    try:
        stage.stage(out, tmp / "repeated")
    except ValueError:
        pass
    else:
        raise ValueError("Should fail with already-patched inputs")
    compile_client(tmp, out)
    check_api()
    print("Frozen Settings overlay and PermissionController source checks passed")


with tempfile.TemporaryDirectory() as temp:
    run(Path(temp))
