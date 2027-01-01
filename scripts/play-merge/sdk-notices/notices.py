"""Disabled notification variant for the sdk-policy host runner."""
from pathlib import Path
import re
from subprocess import run
import test as prior
from generate import PACKAGE, CORE, G, check, files, regular, replace
from full import pinned
from retire import cut

HERE = Path(__file__).resolve().parent
DEX = "8817d851c6d971f376558be79ad2564f5371c4fe949c8f51170b3252b6d1ca56"
REPORT = "b3b21cc363e72059f38c05419f857caec40393bc28afaa204a70f9bc092b3150"
COUNTS = (407, 177)
REMOVED = {
    "Landroid/content/pm/GosPackageState;", "Landroid/content/pm/GosPackageState$Editor;",
    "Landroid/ext/SettingsIntents;", "Landroid/ext/settings/app/AswBlockPlayIntegrityApi;",
}


def inventory(before, after):
    prior.inventory(before, after | REMOVED)
    check(after == {"Landroid/app/compat/gms/GmsCompat;", "Landroid/ext/AppInfoExt;"},
          "unexpected notification variant type inventory")


def audit(root, src, work, revision=6):
    # Check both the incoming overlay and the effective companion after earlier trims.
    for tree in (root, src):
        texts = [regular(tree, n).read_text() for n in files(tree) if n.endswith((".java", ".kt"))]
        def count(token):
            return sum(t.count(token) for t in texts)
        for token, expected in (
            ("PendingActionReceiver.makeWriteBoolPrefAndCancelNotif(", 3),
            ("PendingActionReceiver.makeWriteGosPackageStateAndCancelNotif(", 1),
            ("doNotShowAgainAction(", 4), ("Notifications.generateUniqueNotificationId()", 1),
            (".showPlayIntegrityNotification(", int(tree == root and revision == 6)),
            (".showMissingPostNotifsPermissionNotification(", int(tree == root)),
        ):
            check(count(token) == expected, "unexpected calls to " + token)
    manifest = regular(work / "module", "AndroidManifest.xml").read_text()
    check(manifest.count(".PendingActionReceiver") == 1 and
          '<receiver\n            android:name=".PendingActionReceiver"\n            android:exported="false"' in manifest,
          "receiver must stay private")
    if revision == 6:
        wrapper = pinned(root, "packages/apps/GmsCompat/lib/src/" + PACKAGE +
                         "/lib/playintegrity/PlayIntegrityServiceWrapper.java",
                         "05238300d96c1a2ed97d734801958cafb59079ec3d9fdc466fc5c579855853ee")
        check(".showPlayIntegrityNotification(ctx.getPackageName(), isBlocked);" in wrapper.read_text(),
              "unexpected legacy client")
    else:
        check(revision == 7 and not (root / "packages/apps/GmsCompat/lib").exists(),
              "unexpected standalone client library")
    manager = pinned(root, CORE + "/android/app/NotificationManager.java",
                     "faa01647595ba8cd37d7878897c9b064720a26c9d6893ccb18f7085d22bb0e73")
    check(".showMissingPostNotifsPermissionNotification(pkg);" in manager.read_text()
          and "oneway void showPlayIntegrityNotification(String pkgName, boolean isBlocked);" in
          regular(root / CORE / G, "IClientOfGmsCore2Gca.aidl").read_text(), "client drift")
    pkg = src / PACKAGE
    n = pinned(pkg, "Notifications.kt", "79c1d864e245181709049e7e15881f3feffec607411574d4d0a996a437fe1c79")
    app = pinned(pkg, "App.java", "ee89fdb54a246aba6bae7de2ca9431d7bf3d10552171250ee9813a9b041439e6")
    return n.read_text(), app.read_text()


def decline(pkg):
    f = regular(pkg, "BinderClientOfGmsCore2Gca.kt")
    text = f.read_text()
    for name in ("app.Notification", "app.PendingIntent", "content.pm.GosPackageState",
                 "content.pm.GosPackageStateFlag", "ext.SettingsIntents", "ext.settings.app.AswBlockPlayIntegrityApi"):
        text = replace(text, "import android." + name + "\n", "")
    text = cut(text, '        val TAG = "showPlayIntegrityNotification"', '    override fun onGoogleIdCredentialOptionInit')
    marker = "    override fun onGoogleIdCredentialOptionInit"
    text = replace(text, marker, '''        // One-way request. Never infer an integrity result from the caller's flag.
        if (reportedUnsupported.compareAndSet(false, true)) {
            Log.w("GmsCompat", "Play Integrity notification unsupported in disabled profile")
        }
    }

    private val reportedUnsupported = java.util.concurrent.atomic.AtomicBoolean()

''' + marker)
    method = text.split("override fun showPlayIntegrityNotification", 1)[1].split("private val reportedUnsupported", 1)[0]
    check(method.startswith("""(pkgName: String, isBlocked: Boolean) {
        requireClient(App.ctx(), pkgName)
        val ctx = App.ctx()
        if (ctx.packageManager.getPackageUid(pkgName, 0) != Binder.getCallingUid()) {
            // this method should be called by app itself
            throw SecurityException()
        }"""), "caller check drift")
    check(method.count("isBlocked") == 1 and "Notifications." not in method
          and "PendingActionReceiver" not in method, "untrusted notice")
    f.write_text(text)


def receiver(pkg):
    f = regular(pkg, "PendingActionReceiver.java")
    text = f.read_text().split("    @Override\n    public void onReceive(", 1)
    check(len(text) == 2 and "case ACTION_WRITE_GOS_PACKAGE_STATE_AND_CANCEL_NOTIF" in text[1],
          "unknown receiver")
    text = cut(text[0], "    public static PendingIntent makeWriteGosPackageStateAndCancelNotif(",
               "    private static PendingIntent getPendingIntent(")
    text = cut(text, "import android.content.pm.GosPackageState;", "import android.os.Bundle;")
    text = cut(text, "    private static final String ACTION_WRITE_GOS_PACKAGE_STATE", "    private static final String EXTRA_BOOL_PREF_KEY")
    text = cut(text, "    private static final String EXTRA_GOS_PACKAGE_STATE_FLAG =", "    private static final String EXTRA_NOTIF_ID")
    text = replace(text, "        var i = new Intent(",
                   "        if (!allowed(key, val, notifId)) throw new IllegalArgumentException();\n"
                   "        Intent i = new Intent(")
    f.write_text(text + (HERE / "Receiver.java.in").read_text())
    binder = regular(pkg, "BinderGms2Gca.kt")
    t = binder.read_text()
    check("""override fun showMissingPostNotifsPermissionNotification(callerPkg: String) {
        requireRole(ctx, callerPkg)
        val notifId = synchronized(missingPostNotifsNotifIds) {
            missingPostNotifsNotifIds.getOrPut(callerPkg) {
                Notifications.generateUniqueNotificationId()
            }
        }

        val doNotShowAgain = Notifications.doNotShowAgainAction(
                Notifications.ID_MISSING_POST_NOTIFICATIONS_PERM, notifId, callerPkg)""" in t,
          "unexpected dynamic ID allocation")
    binder.write_text(replace(t, "val missingPostNotifsNotifIds = ArrayMap<String, Int>()",
                              "private val missingPostNotifsNotifIds = PendingActionReceiver.postIds"))
    return f


def fixture(work, java, source, app, sdk, cc, j, opts):
    folder = work / "notice-fixture"
    folder.mkdir()
    host = (HERE / "Host.java.in").read_text().split("\n@@ ")[1:]
    for part in host:
        name, body = part.split("\n", 1)
        (folder / (name.split(".")[-1] + ".java")).write_text(body)
    prefs = app[app.index("public interface MainProcessPrefs"):app.rindex("}")]
    ids = "\n".join("static final int " + k + " = " + v + ";" for k, v in
                    re.findall(r"const val (ID_\w+) = (\d+)", source))
    text = replace(replace((HERE / "Fixture.java.in").read_text(), "PREFS", prefs), "IDS", ids)
    (folder / "Fixture.java").write_text(text)
    (work / "Local.java").write_text(replace(text.split("public class Fixture")[0], "new SharedPreferences()", "null"))
    run([*cc, "-source", "8", "-target", "8", "-bootclasspath", sdk, "-cp", sdk,
         "-proc:none", "-d", "notice-sdk", java, "Local.java"], **opts)
    run([*cc, "--release", "17", "-proc:none", "-d", "notice-host", java, *sorted(folder.glob("*.java"))], **opts)
    run([*j, "-cp", "notice-host", PACKAGE.replace("/", ".") + ".Fixture"], **opts)


def prepare(src, work, host, sdk, cc, j, options, revision=6):
    source, app = audit(host / "overlay/tree", src, work, revision)
    decline(src / PACKAGE)
    java = receiver(src / PACKAGE)
    fixture(work, java, source, app, sdk, cc, j, options)
    caller_test(src / PACKAGE, work, j, options)


def caller_test(pkg, work, j, opts):
    def excerpt(name, start, end):
        text = regular(pkg, name).read_text()
        check(text.count(start) == text.count(end) == 1, "ambiguous notification test inputs")
        return text[text.index(start):text.index(end)]
    role = excerpt("Role.kt", "internal fun requireRole", "internal fun checkProcessRole")
    method = excerpt("BinderClientOfGmsCore2Gca.kt", "    override fun showPlayIntegrityNotification",
                     "    override fun onGoogleIdCredentialOptionInit")
    template = (HERE / "Client.kt.in").read_text()
    (work / "NoticeClient.kt").write_text(replace(replace(template, "@ROLE@", role), "@HANDLER@", method))
    # Reuse the exact toolchain and JDK path checked by the common observer build.
    kotlin = Path(opts["env"]["JAVA_HOME"]).parents[3] / "external/kotlinc"
    run([kotlin / "bin/kotlinc", "-J-Xmx512m", "-J-XX:ActiveProcessorCount=4", "-J-XX:-UsePerfData",
         "-J-Djava.io.tmpdir=" + str(work), "-jvm-target", "17", "-d", "notice-client", "NoticeClient.kt"], **opts)
    run([*j, "-cp", "notice-client:" + str(kotlin / "lib/kotlin-stdlib.jar"), "NoticeClientKt"],
        timeout=20, **opts)
