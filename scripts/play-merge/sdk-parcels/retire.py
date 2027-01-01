"""Retire the executable BinderDef route only inside fresh private working trees."""
from pathlib import Path
from shutil import copytree
from textwrap import dedent, indent

from generate import G, PACKAGE, regular, replace, check, files
from wire import adapt

HERE = Path(__file__).resolve().parent
ENDPOINTS = ("IClientOfGmsCore2Gca", "IGms2Gca")


def cut(text, first, last):
    check(text.count(first) == 1, "ambiguous start " + first)
    start = text.index(first)
    return text[:start] + text[text.index(last, start):]


def stage(core, observer, work):
    fw = copytree(core, work / "new-core")
    for n in files(observer / "framework"):
        (fw / n).write_bytes(regular(observer / "framework", n).read_bytes())
    for n in ("BinderDef.java", "HybridBinder.java", "BinderDef.aidl"):
        regular(fw, "android/os/" + n).unlink()
    g = fw / G
    for name in ENDPOINTS:
        f = regular(g, name + ".aidl")
        t = replace(f.read_text(), "import android.os.BinderDef;\n", "")
        f.write_text(replace(t, "@nullable BinderDef maybeGetBinderDef(", "int noteBinderUse("))

    # Preserve the original process/role split, failure path and duplicate suppression.
    # Remove the dynamic loader, cache of definitions and broadcast-triggered restarts.
    f = regular(g, "GmcBinderDefs.java")
    original = f.read_text()
    rpc = original[original.index("        Context ctx =", original.index("    private static BinderDef")):]
    rpc = rpc[:rpc.index("        synchronized (seenInterfaces)")]
    rpc = replace(rpc, "BinderDef maybeBinderDef;", "int result;")
    rpc = replace(rpc, "maybeBinderDef =", "result =", 2)
    rpc = replace(rpc, ".maybeGetBinderDef(", ".noteBinderUse(", 2)
    imports = ("app.ActivityThread", "app.compat.gms.GmsCompat", "content.Context",
               "os.IBinder", "os.RemoteException", "util.ArraySet")
    package = "package com.android.internal.gmscompat;\n\n"
    f.write_text(package + "".join("import android." + n + ";\n" for n in imports) + """
public final class GmcBinderDefs {
    private static final ArraySet<String> seen = new ArraySet<>();

    public static IBinder maybeOverrideBinder(IBinder originalBinder, String iface) {
        synchronized (seen) {
            if (seen.contains(iface)) return null;
        }
""" + rpc + """        BinderUseReply.requireNoOverride(result);
        synchronized (seen) {
            if (seen.size() < 256) seen.add(iface);
        }
        return null;
    }
}
""")
    (g / "BinderUseReply.java").write_text(package + (HERE / "BinderUseReply.java.in").read_text())
    for n in files(fw):
        if n.endswith((".java", ".aidl")):
            t = (fw / n).read_text()
            check("android.os.BinderDef" not in t and "HybridBinder" not in t and
                  "maybeGetBinderDef" not in t, "retired binding remains in " + n)
    return fw


def companion(observer, work):
    app = copytree(observer / "module", work / "module")
    src = app / "src"
    adapt(src)
    pkg = src / PACKAGE
    for name, flag in zip(ENDPOINTS, ("false", "true")):
        f = regular(pkg, "Binder" + name[1:] + ".kt")
        text = replace(f.read_text(), "import android.os.BinderDef\n", "")
        text = replace(text, "override fun maybeGetBinderDef(", "override fun noteBinderUse(")
        text = replace(text, "ifaceName: String): BinderDef?", "ifaceName: String): Int")
        f.write_text(replace(text, "BinderDefs.maybeGetBinderDef(callerPkg, processState, ifaceName, " + flag + ")",
                             "BinderUse.note(callerPkg, processState, ifaceName)"))
    for n in ("BinderDefs.kt", "BinderDefSupplier.kt"):
        regular(pkg, n).unlink()
    (pkg / "BinderUse.kt").write_text((HERE / "BinderUse.kt.in").read_text())
    for n in files(pkg / "location"):
        regular(pkg / "location", n).unlink()
    manifest = regular(app, "AndroidManifest.xml")
    manifest.write_text(replace(manifest.read_text(), """        <activity
            android:name=".location.StubResolutionActivity"
            android:exported="true" />
""", ""))

    ui = regular(pkg, "MainFragment.kt")
    text = replace(ui.read_text(), "import androidx.preference.SwitchPreferenceCompat\n", "")
    text = replace(text, "import com.android.internal.gmscompat.GmsCompatApp\n", "")
    text = cut(text, "            SwitchPreferenceCompat(ctx).apply {", "            screen.addPref().apply {")
    text = cut(text, "        val psHasAnyLocationPerm =", "        var addPsSettingsButton =")
    text = cut(text, "        var addSelfSettingsButton =", "            val hasFullLocationPermission =")
    text = cut(text, "            var gmsNetworkLocationEnabled =", "            val appOpsManager =")
    begin = text.index("            val hasFullLocationPermission =")
    end = text.index("        }\n        if (sb.length == 0)", begin)
    text = text[:begin] + indent(dedent(text[begin:end]), "        ") + text[end + 10:]
    text = cut(text, "            } else if (addSelfSettingsButton)", "            }\n            if (addEnableLocationButton)")
    ui.write_text(text)
    for name in files(pkg):
        check("BinderDef" not in (pkg / name).read_text(), "app binder supplier remains")
    return src
