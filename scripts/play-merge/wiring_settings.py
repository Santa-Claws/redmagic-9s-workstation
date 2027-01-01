"""Settings-only adjustments on a verified in-memory review tree."""
from hashlib import sha256

ROOT = "packages/apps/Settings/"
APPS = ROOT + "res/xml/apps.xml"
PRIVATE = ROOT + "res/xml/private_space_settings.xml"
STRINGS = ROOT + "res/values/strings_ext.xml"
CONTROLLER = ROOT + "src/com/android/settings/applications/GmsCompatAppController.java"

PINS = {
    APPS: "5f46a052a3acb6e3d626fe658fcf56063d19c8c8b747cbf901d685092783e550",
    PRIVATE: "d984bae118f9f8fefcf8cbaf2f5f2c72e981dc138e55f5a72751066115579cee",
    STRINGS: "5ece48131a90b4abac25bc1e6de032fa8a4ee2cab9dcc5a31280d5b1c866e0ad",
    CONTROLLER: "3257e61c8d0d77934095db31b682f99b2112fa1b9390da6c8a42ddbce444dbb4",
}


def apply(frozen, after):
    """Return a copy. Keep Lineage profile settings, with one Owner-only Play link."""
    for name, pin in PINS.items():
        if sha256(after[name]).hexdigest() != pin:
            raise ValueError("Unreviewed Settings input " + name)
    private = (frozen / PRIVATE).read_bytes()
    if sha256(private).hexdigest() != "8aff17b5a56df2a81b9148419b95fabac47b05d3009843a82a85f1a8a16a223f":
        raise ValueError("Unexpected Lineage Private Space preferences")

    after = after.copy()
    after[PRIVATE] = private
    apps = after[APPS]
    start = apps.index(b'    <Preference\n        android:key="sandboxed_google_play_work_profile"')
    after[APPS] = apps[:start] + apps[apps.index(b"</PreferenceScreen>", start):]
    lines = after[STRINGS].splitlines(keepends=True)
    for i, line in enumerate(lines):
        if b'name="sandboxed_google_play_work_profile"' in line:
            lines[i] = b""
        if b'name="sandboxed_google_play"' in line:
            lines[i] = b'    <string name="sandboxed_google_play">Google Play compatibility (experimental)</string>\n'
        if b'name="app_play_integrity_top_intro"' in line:
            lines[i] = (b'    <string name="app_play_integrity_top_intro">Apps can use Play Integrity to check '
                        b'the device and operating system. Some apps may reject a modified system or an unlocked '
                        b'bootloader. Blocking these checks may prevent apps from working.</string>\n')
    after[STRINGS] = b"".join(lines)
    data = after[CONTROLLER]
    for cls in (b"android.annotation.Nullable", b"android.util.Log",
                b"com.android.settings.privatespace.PrivateSpaceMaintainer"):
        data = data.replace(b"import " + cls + b";\n", b"")
    after[CONTROLLER] = data[:data.index(b"    @Nullable")] + b'''    private Intent settingsIntent() {
        return new Intent(GmsCompatApp.PKG_NAME + ".SETTINGS_LINK")
                .setClassName(GmsCompatApp.PKG_NAME, GmsCompatApp.PKG_NAME + ".MainActivity");
    }

    @Override
    public int getAvailabilityStatus() {
        if (UserHandle.myUserId() != UserHandle.USER_SYSTEM
                || mContext.getUserId() != UserHandle.USER_SYSTEM
                || !"sandboxed_google_play".equals(getPreferenceKey())) {
            return DISABLED_FOR_USER;
        }
        var target = settingsIntent().resolveActivityInfo(mContext.getPackageManager(),
                android.content.pm.PackageManager.MATCH_SYSTEM_ONLY);
        return target != null && target.exported && target.applicationInfo.isSystemApp()
                && GmsCompat.isEnabledFor(GmsInfo.PACKAGE_GMS_CORE, UserHandle.USER_SYSTEM)
                ? AVAILABLE : DISABLED_FOR_USER;
    }

    @Override
    public boolean handlePreferenceTreeClick(Preference preference) {
        if (!TextUtils.equals(preference.getKey(), getPreferenceKey())
                || getAvailabilityStatus() != AVAILABLE) {
            return false;
        }
        try {
            mContext.startActivity(settingsIntent().addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            return true;
        } catch (android.content.ActivityNotFoundException | SecurityException unavailable) {
            return false;
        }
    }
}
'''
    return after
