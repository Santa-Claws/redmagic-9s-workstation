"""Stage the disabled public SDK variant under the caller's temporary output."""
from pathlib import Path
import re
from zipfile import ZipFile

import notices
from generate import PACKAGE, CORE, G, check, files, regular, replace
from full import pinned
from public_module import java_base

HERE = Path(__file__).resolve().parent
PUBLIC_SDK = True
DEX = "9e0666bf1af4d50e78054f2b77938a92b03fc35f68dcd06092efa7bd40025bd0"
REPORT = "d74d472ee0bef1b892b05f8477dbfe7eeffcd185c9ae6408cc972692e9812bc5"
COUNTS = (398, 168)
REMOVED = {"Landroid/app/compat/gms/GmsCompat;", "Landroid/ext/AppInfoExt;"}
LOCAL = "app.grapheneos.gmscompat.DisabledContract."


def inventory(before, after):
    notices.inventory(before, after | REMOVED)
    check(not after, "unexpected non-SDK types")


def contract(core):
    # Copy just these compile-time constants from the verified disabled side.
    # No framework class definition, implementation or method is copied.
    kinds = {
        "android/ext/PackageId": [item for name in ("GMS_CORE", "PLAY_STORE", "ANDROID_AUTO",
                                                     "G_SEARCH_APP", "BUGLE")
                                  for item in (name, name + "_NAME")],
        G + "/GmsInfo": ["PACKAGE_GMS_CORE", "PACKAGE_PLAY_STORE"],
        G + "/GmsHooks": ["PERSISTENT_GmsCore_PROCESS"],
        G + "/GmsCompatApp": ["PKG_NAME", "KEY_BINDER", "RPC_GET_BINDER_IGms2Gca",
                              "RPC_GET_BINDER_IClientOfGmsCore2Gca"],
    }
    lines = ["package app.grapheneos.gmscompat;", "public final class DisabledContract {",
             "    private DisabledContract() {}"]
    for path, names in kinds.items():
        text = regular(core, path + ".java").read_text()
        cls = path.split("/")[-1]
        lines.extend(["    public static final class " + cls + " {", "        private " + cls + "() {}"])
        for name in names:
            field, = re.findall(r"(?m)^    (?:/\*\* @hide \*/ )?(?:public static final )?"
                                r"((?:int|String) " + name + r" = [^;\n]+;)", text)
            if cls == "GmsHooks":
                field = replace(field, '= PACKAGE_GMS_CORE + ".persistent";',
                                '= GmsInfo.PACKAGE_GMS_CORE + ".persistent";')
            lines.append("        public static final " + field)
        lines.append("    }")
    return "\n".join(lines + ["}", ""])


def change(pkg, name, *pairs):
    f = regular(pkg, name)
    text = f.read_text()
    for pair in pairs:
        text = replace(text, *pair)
    f.write_text(text)


def identity(pkg):
    role = regular(pkg, "Role.kt")
    text = role.read_text()
    start = text.index("internal fun requireRole(")
    end = text.index("internal fun checkProcessRole(")
    check("restricted && !GmsCompat.isEnabledFor(app, false)" in text[start:end],
          "unexpected incoming role policy")
    role.write_text(text[:start] + """internal fun requireRole(ctx: Context, expected: String?): String =
    SdkIdentity.requireRole(ctx, expected)

internal fun requireClient(ctx: Context, expected: String?): String =
    SdkIdentity.requireClient(ctx, expected)

""" + text[end:])
    change(pkg, "Role.kt", ("import android.content.pm.PackageManager\n", ""))
    change(pkg, "Utils.kt", ("import com.android.internal.gmscompat.GmsInfo\n",
                             "import com.android.internal.gmscompat.GmsInfo\nimport android.ext.PackageId\n"),
           ("""    try {
        return App.ctx().packageManager.getApplicationInfo(pkg, 0).ext().packageId == id
    } catch (e: PackageManager.NameNotFoundException) {
        return false
    }""", """    val expected = when (id) {
        PackageId.GMS_CORE -> PackageId.GMS_CORE_NAME
        PackageId.PLAY_STORE -> PackageId.PLAY_STORE_NAME
        else -> return false
    }
    return pkg == expected && SdkIdentity.isEnabledFor(App.ctx(), pkg)"""))
    change(pkg, "MainActivity.kt", ("""        if (!GmsCompat.isEnabledFor(packageManager.getAppInfoOrNull(PackageId.GMS_CORE_NAME), false)) {
            val uri = Uri.parse(USAGE_GUIDE_URL)
            startActivity(Intent(Intent.ACTION_VIEW, uri))""",
                                      """        if (!SdkIdentity.isEnabledFor(this, PackageId.GMS_CORE_NAME)) {"""))
    change(pkg, "Notifications.kt",
           ("GmsCompat.isEnabledFor(ctx.packageManager.getAppInfoOrNull(GmsInfo.PACKAGE_PLAY_STORE), false)",
            "SdkIdentity.isEnabledFor(ctx, GmsInfo.PACKAGE_PLAY_STORE)"))
    change(pkg, "Const.java", ("GmsCompat.isDevBuild()", "false"), ("ENABLE_LOGGING = true;", "ENABLE_LOGGING = false;"))
    change(pkg, "configui/BaseGosConfigFragment.kt",
           ("pkgManager.getAppInfoOrNull(PackageId.PLAY_STORE_NAME)?.ext()?.packageId == PackageId.PLAY_STORE",
            "app.grapheneos.gmscompat.checkPackageId(PackageId.PLAY_STORE_NAME, PackageId.PLAY_STORE)"))
    change(pkg, "configui/IssueCheck.kt",
           ("appInfo.ext().packageId == packageId", "app.grapheneos.gmscompat.checkPackageId(packageName, packageId)"))
    for name in ("Role.kt", "MainActivity.kt", "Notifications.kt", "Const.java"):
        suffix = ";\n" if name.endswith(".java") else "\n"
        change(pkg, name, ("import android.app.compat.gms.GmsCompat" + suffix, ""))


def prepare(src, work, host, sdk, cc, j, options, revision=6):
    notices.prepare(src, work, host, sdk, cc, j, options, revision=revision)
    pkg = src / PACKAGE
    identity(pkg)
    # Ordinary companions cannot diagnose another package's Wi-Fi AppOp or
    # rely on hidden process-state constants for notification dispatch.
    pinned(pkg, "NotableInterface.kt", "b7691f41f88392fb04102b46331d0749ec89e2665e114f7e4c1870aa8b4c22b2").unlink()
    pinned(pkg, "BinderUse.kt", "b1b01e4396deffd948b117f918c92105aa9b00cb0e093262854425e178272835")
    change(pkg, "BinderUse.kt",
           ("    private val notices = NotableInterface.values().associateBy { it.ifaceName }\n", ""),
           ("""        notices[ifaceName]?.let { notice ->
            App.bgExecutor().execute {
                notice.onAcquiredByClient(callerPkg, processState)
            }
        }
""", ""))
    ui = pinned(pkg, "MainFragment.kt", "97ba56a339cbbc7dd3e9ea14ded37a040d11379e79442b12e13efb44b43b18ca")
    t = ui.read_text()
    ui.write_text(t[:t.index("        val appOpsManager =")] + t[t.index("        val psHasBtScanPerm ="):])
    change(pkg, "MainFragment.kt", ("import android.app.AppOpsManager\n", ""),
           ("import android.content.pm.PackageManager.PackageInfoFlags\n", ""))
    change(src, "com/android/server/location/fudger/LocationFudger.java",
           ("import com.android.internal.annotations.GuardedBy;", "import androidx.annotation.GuardedBy;"),
           ("import com.android.internal.annotations.VisibleForTesting;", "import androidx.annotation.VisibleForTesting;"))
    for name in files(src):
        if name.endswith((".kt", ".java")):
            f = regular(src, name)
            t = f.read_text()
            t = t.replace("import android.ext.PackageId", "import " + LOCAL + "PackageId")
            t = t.replace("import com.android.internal.gmscompat.", "import " + LOCAL)
            t = t.replace("import android.annotation.Nullable;", "import androidx.annotation.Nullable;")
            check(".ext()" not in t and "import com.android.internal." not in t, "internal reference")
            f.write_text(t)
    with (pkg / "DisabledContract.java").open("x") as stream:
        stream.write(contract(host / "overlay/tree" / CORE))
    pinned(pkg, "DisabledContract.java", "6fa67d2f685abf397f3ee50c80a18a8c0d3b9fd1f0d70e30181323542bc2bc31")
    helper = pinned(HERE.parent / "sdk-identity", "SdkIdentity.java.in",
                    "e1ba412affe1c32073049b0a04338a0e3598951394952506b835d38a0e26cb98")
    with (pkg / "SdkIdentity.java").open("xb") as stream:
        stream.write(helper.read_bytes())


def check_dependencies(deps):
    # The observer build pins the entire set first. Also check namespaces here
    # so a future refresh cannot silently supply missing platform classes.
    for path in deps:
        with ZipFile(path) as jar:
            seen = set()
            for name in jar.namelist():
                if not name.endswith(".class"):
                    continue
                check(name not in seen and not name.startswith("META-INF/versions/") and "\\" not in name
                      and not {"", ".", ".."}.intersection(name.split("/")), "ambiguous dependency class " + name)
                seen.add(name)
                check(not name.startswith(("android/", "java/", "javax/", "dalvik/", "com/android/",
                                           "sun/", "app/grapheneos/", "org/apache/harmony/"))
                      or name.startswith(("android/support/", "javax/annotation/", "com/android/settingslib/")),
                      "dependency defines a reserved type " + name)


def sdk_sources(java, safe, ref, work, deps):
    check_dependencies(deps)
    # Exclude generated platform feature flags. Only an annotation on a type
    # relocated into this app used the flag. Keep the SafeParcel processor.
    target = work / "sdk-safeparcel"
    target.mkdir()
    result = []
    skipped = removed = 0
    for f in java:
        if f.parent == ref / "generated/com/android/appsearch/flags":
            skipped += 1
            continue
        if f.parent == safe:
            text = f.read_text()
            if "import android.annotation.FlaggedApi;" in text:
                for statement in ("import android.annotation.FlaggedApi;", "import com.android.appsearch.flags.Flags;",
                                  "    @FlaggedApi(Flags.FLAG_ENABLE_SAFE_PARCELABLE_2)"):
                    text = replace(text, statement + "\n", "")
                removed += 1
            f = target / f.name
            f.write_text(text.replace("import android.annotation.", "import androidx.annotation."))
        result.append(f)
    check((skipped, removed) == (5, 1), "unexpected flags inputs")
    return result


def validate(frozen, stock, original, work):
    from gate import verify
    out = work / "resources"
    out.mkdir(mode=0o700)
    check(not verify(frozen, stock, original, out, work / "compat.zip", DEX),
          "unresolved SDK companion types")
    print("Own code built against SDK 36. Checking the dependency DEX separately.", flush=True)
    import runtime
    check(runtime.verify(frozen, stock, work, out) == "blocked-reflection", "unexpected runtime finding")
    print("Expected restricted library references reproduced. Device deployment blocked.")
