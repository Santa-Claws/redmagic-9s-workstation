"""Build a framework-only source set over the clean, restricted SDK protocol inputs."""
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / n) for n in ("sdk-core", "sdk-app")]
from run_sdk import policy_runner as runner
import protocol
from generate import G, CORE, aggregate, files, check, replace

BASE = "1acff9f2be40dc17573c05f0bb2a850e1eec7042c613a8da2ca0c6927e093aee"
PROTOCOL = "92b5ed07a1f83887eac36b31083b4b73fc329ce7bcae047886d081dfa286ae5c"
FINAL = "873bbfe1a7f928e6ee1844ea5ad1e73e5c77add6f533e36e8e5f077d576489d3"
RETIRED = {G + "/" + name + ".java" for name in
           ("BinderGca2Gms", "EmulatedObservers", "GmcBinderDefs", "BinderUseReply")}
PREFIX = "frameworks/base/"
OMIT = {PREFIX + p for p in (
    "services/core/Android.bp", "services/java/com/android/server/SystemServer.java",
    "core/jni/com_android_internal_os_Zygote.cpp",
    "packages/SettingsProvider/src/com/android/providers/settings/SettingsProvider.java",
    "packages/ExternalStorageProvider/src/com/android/externalstorage/ExternalStorageProvider.java",
    "core/res/res/layout/app_anr_dialog.xml", "core/res/res/layout/app_error_dialog.xml",
    "core/res/res/values/strings.xml", "core/res/res/values/config_ext.xml",
)}
RETIRED.update({"Android.bp", "android/ext/SettingsIntents.java", "android/ext/LogViewerApp.java"})
SETTINGS = "android/provider/Settings.java"
STOCK_SETTINGS = "133dd9077de01648014111f5d2099d9eee95ed88d331adf0ee9c9e30678504fc"


def verify(tree, n, pin):
    check(tree.resolve(strict=True) == tree and tree.is_dir(), "expected canonical directory")
    for item in tree.rglob("*"):
        check(not item.is_symlink() and (item.is_dir() or item.is_file()), "unexpected directory entry")
    names = files(tree)
    check(len(names) == n and aggregate(tree, names) == pin, "unexpected source set")
    return names


def body(s, signature, new):
    anchor = "\n    " + signature + " {\n"
    check(s.count(anchor) == 1, "changed method")
    first = s.index(anchor) + len(anchor)
    return s[:first] + "        " + new + s[s.index("\n    }", first):]


def settings(stock, file):
    # Both sources are hash-locked. Insert only the imports, namespace helper
    # and five guarded branches. Never change SettingsProvider's method contracts.
    stock_file = stock / CORE / SETTINGS
    data = stock_file.read_bytes()
    check(sha256(data).hexdigest() == STOCK_SETTINGS, "stock Settings changed")
    base = data.decode().splitlines(keepends=True)
    candidate = file.read_text().splitlines(keepends=True)
    chunks = [(48, 48, 49), (108, 110, 111), (3637, 3642, 3656), (3641, 3660, 3668),
              (3714, 3741, 3750), (3767, 3803, 3807), (3783, 3823, 3827), (19473, 19603, 19616)]
    for at, start, end in reversed(chunks):
        check(base[at] == candidate[end] and base[at - 1] == candidate[start - 1], "context drift")
        insert = candidate[start:end]
        if at > 3637:
            check(insert[0].strip() == "if (GmsCompat.isEnabled()) {", "unguarded settings")
        base[at:at] = insert
    file.write_text("".join(base))


def append_transactions(core, stock):
    # Extend the original Binder contracts without moving existing calls.
    methods = {
        "android/content/pm/IPackageInstallerSession.aidl": "    int getId();\n",
        "android/app/IApplicationThread.aidl":
            "\n    void onGosPackageStateChanged(in android.content.pm.GosPackageState state);\n\n",
    }
    for name, insertion in methods.items():
        path = core / name
        original = replace(path.read_text(), insertion, "")
        check(original == (stock / CORE / name).read_text() and original.endswith("}\n"),
              "unexpected AIDL baseline")
        path.write_text(original[:-2] + "\n    " + insertion.strip() + "\n}\n")


def adapt(core, stock):
    append_transactions(core, stock)
    settings(stock, core / SETTINGS)
    app = core / G / "GmsCompatApp.java"
    header = app.read_text().split("package com.android.internal.gmscompat;", 1)[0]
    app.write_text(header + (HERE / "Disabled.java.in").read_text())

    hooks = core / G / "GmsHooks.java"
    text = body(hooks.read_text(), "public static void init(Context ctx, String packageName, String processName)",
                "throw GmsCompatApp.unavailable();")
    text = body(text, "public static IBinder maybeOverrideBinder(IBinder binder)", "return null;")
    text = replace(text, "    static Object configUpdateLock;\n\n", "")
    text = body(text, "static void setConfig(GmsCompatConfig c)", "throw GmsCompatApp.unavailable();")
    hooks.write_text(text)

    resolver = core / "android/content/ContentResolver.java"
    resolver.write_text(replace(resolver.read_text(), "        GmsCompatApp.unregisterObserver(observer);",
                                """        if (GmsCompat.isEnabled()) {
            GmsCompatApp.unregisterObserver(observer);
        }"""))


def stage(tree, fw, dest, stock):
    before = verify(tree, 312, BASE)
    prepared = verify(fw, 138, PROTOCOL)
    check(RETIRED.issubset(prepared) and OMIT.issubset(before), "expected disabled inputs")
    # Construct a new map. Copying over the old overlay would leave the retired
    # android.os types, former provider, parser registration and module rules behind.
    inputs = {name: tree / name for name in before if name.startswith("frameworks/base/")
              and not name.startswith(CORE + "/") and name not in OMIT}
    inputs.update({CORE + "/" + name: fw / name for name in prepared
                   if name not in RETIRED and not name.startswith("android/ext/settings/")})
    dest.mkdir(mode=0o700)
    for name, source in inputs.items():
        out = dest / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(source.read_bytes())
    adapt(dest / CORE, stock)
    verify(dest, 169, FINAL)
