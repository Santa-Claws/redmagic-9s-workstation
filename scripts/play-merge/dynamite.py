#!/usr/bin/env python3
"""Disable the donor proxy and restore stock runtimes in a disposable appconf.py output."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from appconf import run_stage
from trim import check, digest, remove, replace_block

INPUT = "ae6385f0d005a42ad702e7f6ca98dd822b36671d642a1058d71d024f7cfeef21"
STOCK = "82d269eceed118074a42a8f46799cfb5f387500e772e08a970594bcbb928ff1b"
JAVA = "frameworks/base/core/java/"
GMS = JAVA + "com/android/internal/gmscompat/"


def transform(frozen, before):
    check(digest(before) == INPUT, "expected the pinned appconf.py output")
    after = before.copy()
    # Include the module API file and all native sources in this check.
    names = [n for n in before if n.startswith(("libcore/", "bionic/"))]
    names += [JAVA + "android/os/ParcelFileDescriptor.java", JAVA + "android/content/res/ApkAssets.java"]
    stock = {name: (frozen / name).read_bytes() for name in names}
    check(digest(stock) == STOCK, "unexpected frozen runtime files")
    after.update(stock)

    # Eliminate the publisher and both clients. Preserve the Binder contract.
    for path in ("fileservice/FileProxyService.java", "fileservice/GmsCoreFileServerClientHooks.java",
                 "dynamite/GmsDynamiteClientHooks.java"):
        check(not (frozen / GMS / path).exists(), path)
        del after[GMS + path]
    bridge = GMS + "GmsCompatApp.java"
    data = remove(before[bridge], b"import com.android.internal.gmscompat.fileservice.FileProxyService;\n\n")
    data = remove(data, b'    @SuppressWarnings("FieldCanBeLocal")\n    private static FileProxyService gmsCoreFileProxyService;\n')
    data = remove(data, b"                FileProxyService fileProxyService = null;\n")
    data = replace_block(data, b"                    // FileProxyService binder needs",
                         b"                    Handler handler = ctx.getMainThreadHandler();")
    call = b"iGms2Gca.connectGmsCore(processName, gca2Gms, fileProxyService)"
    check(data.count(call) == 1, bridge)
    after[bridge] = data.replace(call, b"iGms2Gca.connectGmsCore(processName, gca2Gms, null)")

    entry = JAVA + "android/app/compat/gms/GmsCompat.java"
    data = remove(before[entry], b"import com.android.internal.gmscompat.fileservice.GmsCoreFileServerClientHooks;\n")
    after[entry] = remove(data, b'''
        if (GmsCompat.isClientOfGmsCore()) {
            GmsCoreFileServerClientHooks.init();
        }
''')
    resolver = JAVA + "android/content/ContentResolver.java"
    data = remove(before[resolver], b"import com.android.internal.gmscompat.dynamite.GmsDynamiteClientHooks;\n")
    init = b"            GmsDynamiteClientHooks.maybeInit(auth);\n\n"
    check(data.count(init) == 2, resolver)
    after[resolver] = data.replace(init, b"")

    # Keep normal flag updates and Play Store broadcasts without patching
    # java.util.Arrays or File for list substitution or OBB failure notifications.
    flags = GMS + "flags/GmsFlagOverrides.java"
    data = remove(before[flags], b"import android.ext.PackageId;\n")
    data = remove(data, b"import java.util.Arrays;\n\n")
    after[flags] = replace_block(data, b"        Arrays.asListHook =", b"        var receiver =")
    store = GMS + "PlayStoreHooks.java"
    data = before[store]
    for cls in (b"android.os.Environment", b"android.content.pm.GosPackageState",
                b"android.content.pm.GosPackageStateFlag"):
        data = remove(data, b"import " + cls + b";\n")
    data = replace_block(data, b"        obbDir = Environment.", b"        Context ctx = GmsCompat.appContext();")
    after[store] = replace_block(data, b"    private static String obbDir;", b"    static Uri packageUri(")

    forbidden = (b"/gmscompat_fd_", b"GmsDynamiteClientHooks", b"GmsCoreFileServerClientHooks",
                 b"modifyClassLoaderPathHook", b"openFdInterceptor", b"lastModifiedHook",
                 b"asListHook", b"mkdirsFailedHook")
    for name, data in after.items():
        check(not name.startswith("art/"), name)
        check(not any(token in data for token in forbidden), name)
        if name.endswith(".aidl"):
            check(data == before[name], name)
        else:
            check(b"FileProxyService" not in data and b"fileProxyService" not in data, name)
    return after


if __name__ == "__main__":
    run_stage(transform, __doc__)
