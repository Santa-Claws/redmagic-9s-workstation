// SPDX-License-Identifier: Apache-2.0
package android.app;

import android.app.ActivityThread.AppBindData;
import android.content.pm.ApplicationInfo;

/**
 * Immutable process-local comparison before and after loading the app.
 * No package queries, class loading from APKs, trust decision or compatibility state.
 */
final class EarlyLaunch {
    private static final String CORE = "com.google.android.gms";
    private static final String STORE = "com.android.vending";

    private final String name;
    private final int uid;
    private final String path;
    private final int stopped;

    private EarlyLaunch(ApplicationInfo a) {
        name = a.packageName;
        uid = a.uid;
        // ApplicationInfo's copy constructor can share mutable split arrays. Retain no arrays.
        path = a.sourceDir;
        stopped = a.flags & ApplicationInfo.FLAG_STOPPED;
    }

    private static boolean declared(String process, ApplicationInfo a) {
        if (a == null || a.classLoaderName != null) return false;
        if (CORE.equals(process)) {
            return "co.g.App".equals(a.className)
                    && "com.google.android.gms.chimera.GmsAppComponentFactory".equals(a.appComponentFactory);
        }
        return STORE.equals(process)
                && "com.google.android.finsky.application.classic.ClassicApplication".equals(a.className)
                && "com.google.android.finsky.appcomponentfactory.PhoneskyAppComponentFactory"
                        .equals(a.appComponentFactory);
    }

    // Called before ActivityThread obtains the app's LoadedApk. No IPC or package I/O.
    static EarlyLaunch capture(AppBindData data, int uid, int user, String process, boolean initial) {
        try {
            if (data == null || data.info != null || !declared(process, data.appInfo)
                    || !OwnerBind.eligible(data, data.appInfo, uid, user, process, process, initial)) {
                return null;
            }
            return new EarlyLaunch(data.appInfo);
        } catch (RuntimeException unavailable) {
            return null;
        }
    }

    // The first reply must refer to the exact launch seen before the request.
    boolean describes(ApplicationInfo app, int currentUid, String process) {
        return currentUid == uid && name.equals(process) && declared(process, app)
                && path.equals(app.sourceDir) && stopped == (app.flags & ApplicationInfo.FLAG_STOPPED)
                && OwnerSnapshot.local(uid, process, app, app);
    }

    // One call after onCreate, before the next main-loop turn. Check both current views
    // against fixed package layouts and the original path. A later worker still has to
    // check PackageManager, signer lineage, the live stopped bit and the other packages.
    boolean matches(AppBindData data, ApplicationInfo loaded, int currentUid, int user,
            String process, boolean initial) {
        try {
            return currentUid == uid && name.equals(process)
                    && data != null && declared(process, data.appInfo) && declared(process, loaded)
                    && path.equals(data.appInfo.sourceDir) && path.equals(loaded.sourceDir)
                    && stopped == (data.appInfo.flags & ApplicationInfo.FLAG_STOPPED)
                    && OwnerBind.eligible(data, loaded, uid, user, process, name, initial);
        } catch (RuntimeException unavailable) {
            return false;
        }
    }
}
