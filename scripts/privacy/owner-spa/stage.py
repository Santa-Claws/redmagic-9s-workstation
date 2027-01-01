"""Add Owner privacy controls to Android 16's Compose App info using the legacy model."""
from pathlib import Path
from runpy import run_path
import sys
from textwrap import dedent, indent

HERE = Path(__file__).resolve().parent
base = run_path(str(HERE.parent / "owner-access/stage.py"))
read, replace = base["read"], base["replace"]
SPA = Path("src/com/android/settings/spa/app/appinfo")
INFO = SPA / "AppInfoSettings.kt"
STORAGE = SPA / "AppStoragePreference.kt"
POLICY = Path("src/com/android/settings/applications/appinfo/OwnerPrivacy.java")
IMPORTS = """import android.app.AppOpsManager
import androidx.compose.runtime.key
import androidx.compose.runtime.produceState
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import com.android.settings.applications.appinfo.OwnerPrivacy
import com.android.settingslib.spa.widget.preference.Preference
import com.android.settingslib.spa.widget.preference.PreferenceModel
import com.android.settingslib.spaprivileged.model.app.opModeFlow
import com.android.settingslib.spaprivileged.model.app.permissionsChangedFlow
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withContext
"""


def shared_policy():
    # Keep one formatter and one pinned PermissionController launch path for both UIs.
    source = read(HERE.parent / "owner-settings" / POLICY.name,
                  "f1da9cdfb023c130404f72e73e13b86710837dd18118c74e224b5bab00fc376b")
    source = replace(source, "import android.content.Intent;",
                     "import android.content.Context;\nimport android.content.Intent;")
    source = replace(source, "final class OwnerPrivacy {",
                     "public final class OwnerPrivacy {" + (HERE / "Rows.java.in").read_text())
    source = replace(source, "allFiles(Activity activity,", "allFiles(Context activity,")
    source = replace(source, "if (app == null || app.uid != entry.uid",
                     """if (!candidate(entry) || !candidate(app) || app.uid != entry.uid
                    || !app.packageName.equals(entry.packageName)
                    || !app.sourceDir.equals(entry.sourceDir)
                    || app.longVersionCode != entry.longVersionCode""")
    start = source.index("        OwnerGrantSummary.State state =")
    end = source.index("        row.setSummary(text);", start)
    formatter = replace(source[start:end], "default: return;", "default: return null;")
    launch = source.index("            PackageManager pm =", end)
    finish = source.index("            hide(pref);", launch)
    # Include the snapshot in the guarded block so a failed recheck never launches a row.
    intent = replace(source[launch:finish], """            PackageManager pm = activity.getPackageManager();
            OwnerGrantSummary latest = snapshot(pm, entry);
            try {""", """            try {
                PackageManager pm = activity.getPackageManager();
                OwnerGrantSummary latest = snapshot(pm, entry);""")
    intent = replace(intent, "ActivityNotFoundException | SecurityException", "RuntimeException")
    source = replace(source[:start], "import android.content.ActivityNotFoundException;\n", "")
    return source + """        String text = summaryText(activity, contacts, grants);
        if (text == null) return;
        row.setSummary(text);
        row.setOnPreferenceClickListener(pref -> {
            if (!open(activity, entry, contacts)) hide(pref);
            return true;
        });
        row.setVisible(true);
    }

    private static String summaryText(Context activity, boolean contacts, OwnerGrantSummary grants) {
""" + formatter + """        return text;
    }

    public static boolean open(Context activity, ApplicationInfo entry, boolean contacts) {
""" + indent(dedent(intent), "        ") + """        Toast.makeText(activity, R.string.tiro_owner_unavailable, Toast.LENGTH_SHORT).show();
        return false;
    }
}
"""


def stage(settings, dest):
    settings, dest = settings.resolve(), dest.resolve()
    if dest.is_relative_to(settings):
        raise ValueError("Output must be separate from Settings")
    app = read(settings / INFO, "384f64becdfb564deffbe1a30fa1aa8e5af782895553f5d1da3708d575c7032e")
    storage = read(settings / STORAGE, "d85357c74d97527e82a5459e2857eb0fc1f73b4333d8d127f6c805e8768882ad")
    app = replace(app, "import android.app.settings.", IMPORTS + "import android.app.settings.")
    app = replace(app, "            AppPermissionPreference(app)",
                  """            AppPermissionPreference(app)
            val owner = ownerRows(app)
            OwnerPermissionRows(app, owner)""")
    app = replace(app, "            AppStoragePreference(app)",
                  "            AppStoragePreference(app, owner?.showSavedAccess == true)")
    app += (HERE / "OwnerRows.kt.in").read_text()
    storage = replace(storage, "fun AppStoragePreference(app: ApplicationInfo)",
                      "fun AppStoragePreference(app: ApplicationInfo, showSavedAccess: Boolean = false)")
    storage = replace(storage, "singleLineSummary = true", "singleLineSummary = !showSavedAccess")
    storage = replace(storage, "getSummary(context, app)", "getSummary(context, app, showSavedAccess)")
    storage = replace(storage, "getSummary(context: Context, app: ApplicationInfo)",
                      "getSummary(context: Context, app: ApplicationInfo, showSavedAccess: Boolean)")
    storage = replace(storage, "            context.getString(R.string.storage_summary_format, size, storageType)",
                      """            val summary = context.getString(R.string.storage_summary_format, size, storageType)
            if (showSavedAccess) context.getString(R.string.tiro_owner_saved_access, summary)
            else summary""")
    files = [(INFO, app), (STORAGE, storage), (POLICY, shared_policy())]
    dest.mkdir()
    for relative, contents in files:
        (dest / relative).parent.mkdir(parents=True, exist_ok=True)
        (dest / relative).write_text(contents)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: stage.py FROZEN_SETTINGS NEW_OVERLAY")
    stage(Path(sys.argv[1]), Path(sys.argv[2]))
