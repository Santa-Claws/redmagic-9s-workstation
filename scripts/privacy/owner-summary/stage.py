"""Overlay the Owner file-access hint without editing the Settings checkout."""
from pathlib import Path
from runpy import run_path
import sys

HERE = Path(__file__).resolve().parent
base = run_path(str(HERE.parent / "owner-access/stage.py"))
SCREEN = Path("src/com/android/settings/applications/appinfo/AppStoragePreferenceController.java")
STRINGS = Path("res/values/tiro_owner_summary.xml")


def stage(settings, dest):
    settings, dest = settings.resolve(), dest.resolve()
    if dest.is_relative_to(settings):
        raise ValueError("Output must be separate from Settings")
    source = base["read"](settings / SCREEN,
                          "83abc25c6bcdb78714ab3c5d4c2de493c9bd51c27449c836aae11849e8cf59c9")
    base["read"]((settings / SCREEN).with_name("AppInfoPreferenceControllerBase.java"),
                 "34af0b229dace7696cedf66b4b095e79841a6fb5bcb504474cadd679ec887e9c")
    if (settings / STRINGS).exists():
        raise FileExistsError(STRINGS)
    source = base["replace"](source,
        "        preference.setSummary(getStorageSummary(mLastResult, isExternal));",
        """        CharSequence summary = getStorageSummary(mLastResult, isExternal);
        final ApplicationInfo app = mAppEntry.info;
        if ("com.instagram.android".equals(app.packageName) && UserHandle.myUserId() == 0
                && app.uid >= android.os.Process.FIRST_APPLICATION_UID
                && app.uid <= android.os.Process.LAST_APPLICATION_UID
                && (app.flags & ApplicationInfo.FLAG_SYSTEM) == 0 && !app.isInstantApp()) {
            summary = mContext.getString(R.string.tiro_owner_saved_access, summary);
        }
        preference.setSummary(summary);""")
    dest.mkdir()
    for relative, contents in [(SCREEN, source), (STRINGS, (HERE / STRINGS.name).read_text())]:
        (dest / relative).parent.mkdir(parents=True)
        (dest / relative).write_text(contents)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: stage.py FROZEN_SETTINGS NEW_OVERLAY")
    stage(Path(sys.argv[1]), Path(sys.argv[2]))
