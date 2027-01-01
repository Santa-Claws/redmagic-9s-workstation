"""Exercise actual endpoint bodies with synthetic Binder and storage stand-ins."""
from hashlib import sha256
from subprocess import run

from generate import G, PACKAGE, HERE, replace
from probe import pinned


def excerpt(text, start, end):
    first = text.index(start)
    return text[first:text.index(end, first)]


def exercise(work, kc, cc, java, stdlib, opts, revision=6, tree=None):
    fw = work / "observer/framework"
    src = work / "observer/module/src" / PACKAGE
    fixtures = work / "fixtures"
    fixtures.mkdir()
    adapter = (fw / G / "EmulatedObservers.java").read_text()
    (fixtures / "EmulatedObservers.java").write_text("\n".join(
        line for line in adapter.splitlines() if not line.startswith("import android.")))
    caller = excerpt((fw / G / "GmsCompatApp.java").read_text(),
                     "    public static boolean registerObserver(", "    static void maybeShowContactsSyncNotification()")
    resolver = excerpt((fw / "android/content/ContentResolver.java").read_text(),
                       "    public final void registerContentObserver(Uri uri, boolean notifyForDescendants,\n"
                       "            ContentObserver observer, @CanBeALL", "    /**\n     * Notify registered observers")
    resolver = replace(resolver, "@CanBeALL @CanBeCURRENT @UserIdInt ", "")
    resolver = replace(resolver, "@NonNull ContentObserver observer", "ContentObserver observer")
    client = replace((HERE / "ClientTest.java.in").read_text(), "@CALLER@", caller)
    if revision == 7:
        client = replace(client, "GmsCompatLib", "GmsCompatTrust", 3)
    (fixtures / "ClientTest.java").write_text(replace(client, "@RESOLVER@", resolver))
    run([*cc, "--release", "17", "-proc:none", "-d", "client-test", *fixtures.glob("*.java")], **opts)
    run([*java, "-cp", "client-test", "com.android.internal.gmscompat.ClientTest"], timeout=20, **opts)

    # Exercise the real adapted companion-UID gate with the existing synthetic PM.
    if revision == 7:
        import sys
        sys.path.insert(0, str(HERE.parent / "api-replay"))
        from standalone_test import test
        test(tree)
    else:
        trust = pinned(HERE.parent, "trust-fixture.java.in",
                       "0dc53900560a0656834b27f2939dbcbab253513a7451e84e3b6b5fe10c3f31cd").read_text()
        trust = replace(trust, "    static void expect(boolean expected) {", """    static void expect(boolean expected) {
        if (isTrustedCompanion(new Context(), -1) || isTrustedCompanion(new Context(), 10001)
                || isTrustedCompanion(new Context(), 10002) != expected) throw new AssertionError("callback UID");""")
        policy = (fw / G / "GmsCompatLib.java").read_text().split("public class GmsCompatLib {")[1].rsplit("}", 1)[0]
        for profile in ("disabled", "fixture"):
            if profile == "fixture":
                for field, value in (("LIB_PIN", 1), ("APP_PIN", 2)):
                    pin = sha256(bytes([value])).hexdigest()
                    policy = replace(policy, field + " = null;", field + ' = "' + pin + '";')
            path = fixtures / "TrustFixture.java"
            path.write_text(replace(trust, "@POLICY@", policy))
            run([*cc, "--release", "17", "-proc:none", "-d", "trust-test", path], **opts)
            run([*java, "-cp", "trust-test", "TrustFixture", profile], timeout=20, **opts)
    print("Companion UID trust checks passed")

    s = (src / "PrivSettings.kt").read_text()
    (fixtures / "PrivSettings.kt").write_text("\n".join(line for line in s.splitlines()
                                                       if not line.startswith("import ")))
    body = excerpt((src / "BinderGms2Gca.kt").read_text(), "    private val settingsOwners",
                   "    override fun getMediaProjectionNotification")
    role = (src / "Role.kt").read_text()
    fixture = pinned(HERE.parent, "settings-tests/Fixtures.kt",
                     "09d1b80dfc0a81950163b1814bde1351700229b7b586922cf43453c44eee1176").read_text()
    context = """class Context {
    companion object { const val MODE_PRIVATE = 0 }
    val packageManager = PackageManager()
}
class PackageManager {
    class NameNotFoundException : RuntimeException()
    var owner = ""
    var shared = false
    var enabled = true
    var eligible = true
    var mismatch = false
    fun getPackagesForUid(uid: Int) = when {
        owner.isEmpty() || uid != Binder.uid -> null
        shared -> arrayOf(owner, "other")
        else -> arrayOf(owner)
    }
    fun getApplicationInfo(name: String, flags: Int): ApplicationInfo {
        check(name == owner && flags == 0)
        return ApplicationInfo(owner, if (mismatch) -1 else Binder.uid, enabled, eligible)
    }
}
class ApplicationInfo(val packageName: String, val uid: Int, val enabled: Boolean, val eligible: Boolean)
object GmsCompat {
    fun isEnabledFor(app: ApplicationInfo, matchDisabled: Boolean) = !matchDisabled && app.eligible
}
"""
    prelude = replace(fixture[:fixture.index("class Uri")], "object Context { const val MODE_PRIVATE = 0 }", context)
    (fixtures / "ServiceTest.kt").write_text(prelude + """
class Registry {
    val ctx = Context()
    var owner: String
        get() = ctx.packageManager.owner
        set(value) { ctx.packageManager.owner = value }
""" + body.replace("override fun", "fun") + "}\n" +
        excerpt(role, "internal fun requireRole", "internal fun checkProcessRole") +
        role[role.index("private val configName"):] + (HERE / "ServiceTest.kt.in").read_text())
    run([*kc, "-d", "service-test", *fixtures.glob("*.kt")], **opts)
    run([*java, "-cp", "service-test:" + str(stdlib), "app.grapheneos.gmscompat.ServiceTestKt"],
        timeout=20, **opts)
