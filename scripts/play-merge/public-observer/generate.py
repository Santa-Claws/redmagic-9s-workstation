"""Prepare an isolated revision 6 or 7 observer experiment. Never enable the module."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "public-companion"))
from adapt import adapt, files
from check import PACKAGE, aggregate, check, regular

G = "com/android/internal/gmscompat"
CORE = "frameworks/base/core/java"


def replace(text, old, new, count=1):
    check(text.count(old) == count, "unexpected observer input: " + old[:48])
    return text.replace(old, new)


def generate(preview, dest, revision=6):
    dest.mkdir(mode=0o700)
    app = dest / "module"
    adapt(preview, app, revision)
    check(aggregate(app, files(app)) == {
        6: "30f94175157621b4d431e23f43a5b5b87f07bb3f29324b09db8bd2999c91cc68",
        7: "379e289c3c11d8ce200c139925748b6a0d29fe49b242f64415c7225605b9cab9",
    }[revision], "expected disabled public-companion experiment")
    pkg = app / "src" / PACKAGE
    original = preview / "tree/packages/apps/GmsCompat/src" / PACKAGE
    internal = "com.android.internal.gmscompat.IEmulatedSettingObserver"
    # Restore only the guarded settings endpoints, keeping all other public substitutions.
    binder = pkg / "BinderGms2Gca.kt"
    old = regular(original, binder.name).read_text()
    start = "    override fun privSettingsRegisterObserver("
    end = "    override fun getMediaProjectionNotification("
    text = binder.read_text()
    text = text[:text.index(start)] + old[old.index(start):old.index(end)] + text[text.index(end):]
    text = replace(text, "android.database.IContentObserver", internal)
    text = replace(text, "IContentObserver", "IEmulatedSettingObserver", 2)
    text = replace(text, "key: String, observer: IEmulatedSettingObserver) {",
                   "key: String, observer: IEmulatedSettingObserver): Boolean {")
    binder.write_text(replace(text, "privSettings.addObserver(", "return privSettings.addObserver("))

    settings = pkg / "PrivSettings.kt"
    s = regular(original, settings.name).read_text()
    s = s[:s.index("    private val observers")] + (HERE / "subscriptions.kt.in").read_text()
    s = replace(s, "import android.database.IContentObserver", "import " + internal + "\nimport android.os.Binder")
    for name in ("net.Uri", "os.Process", "provider.Settings"):
        s = replace(s, "import android." + name + "\n", "")
    settings.write_text(s)
    check(not any("IContentObserver" in (pkg / n).read_text() for n in files(pkg)), "private app reference")

    core = preview / "tree" / CORE
    out = dest / "framework"
    g = out / G
    g.mkdir(parents=True)
    for name in ("EmulatedObservers.java", "IEmulatedSettingObserver.aidl"):
        (g / name).write_bytes((HERE / name).read_bytes())
    aidl = regular(core, G + "/IGms2Gca.aidl").read_text()
    aidl = replace(aidl, "android.database.IContentObserver", internal)
    aidl = replace(aidl, "IContentObserver", "IEmulatedSettingObserver", 2)
    (g / "IGms2Gca.aidl").write_text(replace(aidl, "void privSettingsRegisterObserver",
                                            "boolean privSettingsRegisterObserver"))

    if revision == 7:
        # Call the companion-only UID check. Never synthesize the client loader.
        source = regular(core, G + "/GmsCompatTrust.java").read_bytes()
        (g / "GmsCompatTrust.java").write_bytes(source)
        adapter = g / "EmulatedObservers.java"
        adapter.write_text(replace(adapter.read_text(), "GmsCompatLib.isTrustedCompanion",
                                   "GmsCompatTrust.isTrustedCompanion"))
    else:
        lib = regular(core, G + "/GmsCompatLib.java").read_text()
        lib = replace(lib, "trustedLibrary(Context ctx) {", """trustedLibrary(Context ctx) {
        return trustedLibrary(ctx, -1);
    }

    static boolean isTrustedCompanion(Context ctx, int uid) {
        return uid >= 0 && trustedLibrary(ctx, uid) != null;
    }

    private static android.content.pm.ApplicationInfo trustedLibrary(Context ctx, int expectedUid) {""")
        lib = replace(lib, "if (app == null || app.uid == lib.uid)",
                      "if (app == null || app.uid == lib.uid || (expectedUid >= 0 && app.uid != expectedUid))")
        (g / "GmsCompatLib.java").write_text(lib)

    caller = regular(core, G + "/GmsCompatApp.java").read_text()
    caller = replace(caller, "import android.util.ArraySet;\n", "")
    caller = replace(caller, "        registeredContentObservers = new ArraySet<>();\n", "")
    caller = caller[:caller.index("    private static ArraySet<ContentObserver>")] + """
    public static boolean registerObserver(Uri uri, ContentObserver observer, int userHandle) {
        return EmulatedObservers.intercept(uri, observer, userHandle);
    }

    public static void unregisterObserver(ContentObserver observer) {
        EmulatedObservers.unregister(observer);
    }

""" + caller[caller.index("    static void maybeShowContactsSyncNotification()"):]
    (g / "GmsCompatApp.java").write_text(caller)

    resolver = regular(core, "android/content/ContentResolver.java").read_text()
    resolver = replace(resolver, "GmsCompatApp.registerObserver(uri, observer)",
                       "GmsCompatApp.registerObserver(uri, observer, userHandle)")
    # Run stock releaseContentObserver too. The private adapter never creates a
    # stock transport, so the platform service sees only real stock subscriptions.
    resolver = replace(resolver, """        if (GmsCompat.isEnabled()) {
            if (GmsCompatApp.unregisterObserver(observer)) {
                return;
            }
        }""", """        GmsCompatApp.unregisterObserver(observer);""")
    (out / "android/content").mkdir(parents=True)
    (out / "android/content/ContentResolver.java").write_text(resolver)
