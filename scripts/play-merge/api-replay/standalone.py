"""Build a disabled companion-only source profile from the restricted preview."""
from hashlib import sha256

import restricted
from boundary import check, preview

APP = "packages/apps/GmsCompat/"
CORE = "frameworks/base/core/java/com/android/internal/gmscompat/"
GEN = "system/tools/aidl/generate_java_binder.cpp"
UI = "packages/apps/Settings/src/com/android/settings/applications/GmsCompatAppController.java"
AFTER = "26906adb529a232dc1e91e89740198513fe85c0bba50c041ce13d1bbf5c5f46e"


def one(text, before, after):
    check(text.count(before) == 1, "Unexpected companion trust input")
    return text.replace(before, after)


def trust(text):
    """Keep the factory and provider checks. No signing identity is provisioned."""
    text = one(text, "public class GmsCompatLib {", """/** @hide */
public final class GmsCompatTrust {
    private GmsCompatTrust() {}
""")
    for line in ('    private static final String LIBRARY = "app.grapheneos.gmscompat.lib";',
                 "    private static final String LIB_PIN = null;"):
        text = one(text, line + "\n", "")
    text = one(text, """    private static android.content.pm.ApplicationInfo trustedLibrary(Context ctx) {
        if (LIB_PIN == null || APP_PIN == null || LIB_PIN.equals(APP_PIN)
                || ctx == null || checking.get() != null) return null;""", """    private static android.content.pm.ApplicationInfo trustedApp(Context ctx, int expectedUid) {
        if (APP_PIN == null || ctx == null || checking.get() != null) return null;""")
    text = one(text, """            var lib = verified(pm, LIBRARY, LIB_PIN);
            if (lib == null) return null;
            var app = verified(pm, COMPANION, APP_PIN);
            if (app == null || app.uid == lib.uid) return null;""", """            var app = verified(pm, COMPANION, APP_PIN);
            if (app == null || (expectedUid >= 0 && app.uid != expectedUid)) return null;
            String[] packages = pm.getPackagesForUid(app.uid);
            if (packages == null || packages.length != 1 || !COMPANION.equals(packages[0])
                    || pm.checkUidSignatures(android.os.Process.SYSTEM_UID, app.uid)
                            != PackageManager.SIGNATURE_NO_MATCH) return null;""")
    text = one(text, "            return lib;", "            return app;")
    text = one(text, "        return trustedLibrary(ctx) != null;", """        return trustedApp(ctx, -1) != null;
    }

    static boolean isTrustedCompanion(Context ctx, int uid) {
        return uid >= 0 && trustedApp(ctx, uid) != null;""")
    check("private static final String APP_PIN = null;" in text and "LIB_PIN" not in text,
          "Trust must be unprovisioned")
    return text


def transform(seed):
    check(len(seed) == 339, "Expected restricted inventory")
    remove = {n for n in seed if n.startswith(APP + "lib/")}
    check(len(remove) == 25, "Unexpected library inventory")
    remove.update({GEN, CORE + "IGmsCompatLib.java"})
    files = {n: b for n, b in seed.items() if n not in remove}
    bp = APP + "Android.bp"
    files[bp] = one(files[bp].decode(), '    required: ["GmsCompatLib"],\n', "").encode()
    files[CORE + "GmsCompatTrust.java"] = trust(files.pop(CORE + "GmsCompatLib.java").decode()).encode()
    for name, count in [(CORE + "GmsCompatApp.java", 4), (UI, 1)]:
        check(files[name].count(b"GmsCompatLib.isTrusted(") == count, "Trust call drift")
        files[name] = files[name].replace(b"GmsCompatLib.isTrusted(", b"GmsCompatTrust.isTrusted(")
    for name, value in files.items():
        check(not name.startswith("system/tools/aidl/") and b"GmsCompatLib" not in value
              and b"app.grapheneos.gmscompat.lib" not in value, "Client library dependency " + name)
    check(len(files) == 312 and GEN not in files, "Unexpected standalone source set")
    return files


def verify(source, original):
    seed, _ = restricted.verify(source, original)
    clean, manifest = preview.inventory(source, transform(seed), restricted=True, standalone=True)
    check(len(clean) == 312 and sha256(manifest).hexdigest() == AFTER,
          "Unexpected standalone preview " + sha256(manifest).hexdigest())
    return clean, manifest


def materialize(source, original, dest):
    return restricted.boundary.write(dest, *verify(source, original))
