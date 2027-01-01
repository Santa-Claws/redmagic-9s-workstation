"""Generate changed files only. Inputs are always read-only."""
import hashlib
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
BASE = Path("src/com/android/settings/applications/appinfo")
CONTROLLER = BASE / "AppPermissionPreferenceController.java"
FRAGMENT = BASE / "AppInfoDashboardFragment.java"
LAYOUT = Path("res/xml/app_info_settings.xml")
STRINGS = Path("res/values/tiro_owner_privacy.xml")


def checked(path, expected):
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(f"Review changed upstream input: {path.name}")
    return content.decode()


def insert_after(text, anchor, extra):
    if text.count(anchor) != 1:
        raise ValueError("Expected one upstream anchor")
    return text.replace(anchor, anchor + extra)


def stage(settings, dest):
    fragment = checked(settings / FRAGMENT,
                       "860fb581efabf9208708fd6d8fc5e9a68f3a05165f5f0114873197302f13a02a")
    layout = checked(settings / LAYOUT,
                     "b1fb65346c1fb2e4332981fb783095ecef02f1d41f1fbbfc572040f2dc819931")
    fragment = insert_after(fragment, "        mState.ensureIcon(mAppEntry);",
                            "\n        OwnerPrivacy.refresh(getActivity(), getPreferenceScreen(), mAppEntry.info);")
    controller = checked(settings / CONTROLLER,
                         "72807bdbb395232cc498a2508325596f3cf942c5999e8eace198f00991cec439")
    # Reuse the existing onStart/onStop listener and its main-thread dispatch.
    # Leave the original permission-summary refresh on every event untouched.
    anchor = "            uid -> updateState(mPreference);"
    if controller.count(anchor) != 1:
        raise ValueError("Expected one permissions callback")
    controller = controller.replace(anchor, """            uid -> {
                updateState(mPreference);
                if (mParent != null) mParent.refreshOwnerPrivacyForUid(uid);
            };""")
    fragment = insert_after(fragment, """    ApplicationsState.AppEntry getAppEntry() {
        return mAppEntry;
    }""", """

    void refreshOwnerPrivacyForUid(int uid) {
        if (!isResumed() || getView() == null || mAppEntry == null || mAppEntry.info == null
                || mAppEntry.info.uid != uid) return;
        OwnerPrivacy.refresh(getActivity(), getPreferenceScreen(), mAppEntry.info);
    }""")
    anchor = 'settings:controller="com.android.settings.applications.appinfo.AppPermissionPreferenceController" />'
    rows = "".join(f'''

    <Preference
        android:key="{key}"
        android:title="@string/{key}"
        settings:isPreferenceVisible="false"
        settings:searchable="false" />''' for key in ("tiro_owner_contacts", "tiro_owner_media", "tiro_owner_all_files"))
    layout = insert_after(layout, anchor, rows)
    ET.fromstring(layout)
    ET.parse(HERE / STRINGS.name)
    files = {FRAGMENT: fragment, LAYOUT: layout, CONTROLLER: controller}
    for name in [STRINGS, BASE / "OwnerPrivacy.java", BASE / "OwnerGrantSummary.java"]:
        if (settings / name).exists():
            raise FileExistsError(name)
        files[name] = (HERE / name.name).read_text()
    dest = dest.resolve()
    if dest.is_relative_to(settings.resolve()):
        raise ValueError("Choose an empty destination outside the source tree")
    dest.mkdir()
    for name, text in files.items():
        (dest / name).parent.mkdir(parents=True, exist_ok=True)
        (dest / name).write_text(text)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: stage.py SETTINGS NEW_OUTPUT_DIRECTORY")
    stage(*map(Path, sys.argv[1:]))
