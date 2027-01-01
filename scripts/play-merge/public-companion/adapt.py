"""Revision 6 or 7 application-only experiment. Never write to the supplied preview."""
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import PACKAGE, aggregate, check, generate, regular


def files(root, pattern="*"):
    return sorted(str(p.relative_to(root)) for p in root.rglob(pattern) if p.is_file())


def adapt(preview, dest, revision=6):
    """Write a fresh copy of the complete disabled module into a private workspace."""
    dest = dest.absolute()
    app = preview / "tree/packages/apps/GmsCompat"
    names = files(app)
    check(aggregate(app, names) == {
        6: "2772e4b67ebb77c00725de3bc7fc7d9e1fb08f9f77c1d670c022bbd415c2abb0",
        7: "a6210a53a67965adc5347cc2db7605b174f950554ef029502426faa79f8e1fdf",
    }[revision], "unexpected disabled module")
    dest.mkdir(mode=0o700, exist_ok=False)
    pkg = dest / "src" / PACKAGE
    pkg.parent.mkdir(parents=True)
    generate(preview, pkg, revision)
    for name in names:
        target = dest / name
        if not target.exists() and target != pkg / "TempServiceBinding.java":
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(regular(app, name).read_bytes())

    def replace(path, before, after, count=1):
        path = pkg / path
        s = path.read_text()
        check(s.count(before) == count, "source changed in " + path.name)
        path.write_text(s.replace(before, after))

    def trim(path, start, stop, replacement=""):
        path = pkg / path
        s = path.read_text()
        i = s.index(start)
        j = s.index(stop, i + 1) if stop else len(s)
        path.write_text(s[:i] + replacement + s[j:])

    activity = "MainActivity.kt"
    notifications = "Notifications.kt"
    # Both callers operate in their current app user. Retain disabled-package and role gates.
    for path, name, prefix in [(activity, "PackageId.GMS_CORE_NAME", ""),
                               (notifications, "GmsInfo.PACKAGE_PLAY_STORE", "ctx.")]:
        replace(path, f"GmsCompat.isEnabledFor({name}, {prefix}userId)",
                f"GmsCompat.isEnabledFor({prefix}packageManager.getAppInfoOrNull({name}), false)")
    system = ".getSystemService(android.os.UserManager::class.java)?.isSystemUser"
    replace(notifications, "ctx.userId == 0", "ctx" + system + " == true")
    issue = "configui/IssueCheck.kt"
    replace(issue, "Process.myUserHandle().identifier != 0", "context" + system + " != true")
    replace(issue, "import android.os.Process\n", "")

    client = "BinderClientOfGmsCore2Gca.kt"
    replace(client, "GosPackageState.get(pkgName, ctx.userId)",
            "GosPackageState.get(pkgName, android.os.Process.myUserHandle())")
    # This oneway callback is solely a reminder. No private credential discovery.
    trim(client, "        if (!GmsCompat.isEnabledFor(PackageId.GMS_CORE_NAME", None,
         '        Log.d("GmsCompat", "Credential provider reminder unsupported")\n    }\n}\n')
    replace(client, "requireClient(App.ctx(), null)\n        val ctx = App.ctx()\n        Log.d",
            "requireClient(App.ctx(), null)\n        Log.d")
    for name in ("android.app.compat.gms.GmsCompat", "android.content.Context", "android.content.Intent",
                 "android.credentials.CredentialManager", "android.ext.PackageId", "android.net.Uri",
                 "android.provider.Settings", "androidx.core.content.getSystemService"):
        replace(client, "import " + name + "\n", "")

    # Keep both Binder signatures and caller checks. The client would treat a normal
    # registration return as success, so decline explicitly before retaining a token.
    binder = "BinderGms2Gca.kt"
    for method in ("addObserver(ns, key, observer)", "removeObserver(observer)"):
        replace(binder, "privSettings." + method, 'throw SecurityException("Settings observers unsupported")')
    replace(binder, "val privSettings = callerSettings()\n        checkSetting(ns, key, observer = true)",
            "callerSettings()\n        checkSetting(ns, key, observer = true)")
    replace(binder, "val privSettings = callerSettings()\n        throw SecurityException",
            "callerSettings()\n        throw SecurityException")
    trim("PrivSettings.kt", "import android.database.IContentObserver", "internal class PrivSettings")
    trim("PrivSettings.kt", "        // Only global and secure allow observers.", None,
         "        return true\n    }\n}\n")

    # No fallback values for missing or malformed extras. Read before any side effect.
    receiver = "PendingActionReceiver.java"
    replace(receiver, "context.getUser()", "android.os.Process.myUserHandle()")
    replace(receiver, "                int notifId = extras.getNumber(EXTRA_NOTIF_ID);\n", "", 2)
    replace(receiver, "        switch (intent.getAction()) {", """        if (extras == null || intent.getAction() == null ||
                !(extras.get(EXTRA_NOTIF_ID) instanceof Integer notifId)) return;
        switch (intent.getAction()) {""")
    replace(receiver, "boolean value = extras.getBoolean2(EXTRA_BOOL_PREF_VALUE);",
            "if (key == null || !(extras.get(EXTRA_BOOL_PREF_VALUE) instanceof Boolean value)) return;")
    trim(receiver, "                @GosPackageStateFlag.Enum int gosPsFlag", "                GosPackageState.Editor",
         """                if (pkgName == null ||
                        !(extras.get(EXTRA_GOS_PACKAGE_STATE_FLAG) instanceof Integer gosPsFlag) ||
                        !(extras.get(EXTRA_GOS_PACKAGE_STATE_FLAG_VALUE) instanceof Boolean gosPsFlagValue)) return;

""")

    # Preserve the scalar coarse-location algorithm and monotonic time base.
    loc = dest / "src/com/android/server/location/fudger/LocationFudger.java"
    replace(loc, "import android.location.LocationResult;\n", "")
    replace(loc, "import java.time.Clock;", "import java.util.function.LongSupplier;")
    replace(loc, "Clock mClock", "LongSupplier mClock")
    replace(loc, "Clock clock", "LongSupplier clock")
    replace(loc, "SystemClock.elapsedRealtimeClock()", "SystemClock::elapsedRealtime")
    replace(loc, "mClock.millis()", "mClock.getAsLong()", 2)
    trim(loc, '    @GuardedBy("this")\n    @Nullable private LocationResult', "    public LocationFudger")
    trim(loc, "    /**\n     * Coarsens a LocationResult", "    /**\n     * Create a coarse location")
    check("enabled: false," in (dest / "Android.bp").read_text(), "review module enabled")
    for source in (dest / "src").rglob("*"):
        if source.suffix in (".kt", ".java"):
            check(not re.search(r"\b(TempServiceBinding|userId|getUserId|getBoolean2|getNumber|"
                                r"onChangeEtc|getCredentialProviderServices|android\.location\.LocationResult)\b",
                                source.read_text()), "unexpected link in " + source.name)
