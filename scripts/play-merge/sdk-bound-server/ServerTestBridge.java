// SPDX-License-Identifier: Apache-2.0
package com.android.server.am;

import android.content.pm.ApplicationInfo;
import com.android.server.pm.PackageManagerLocal.UnfilteredSnapshot;

/** Host tests only. Excluded from both Android builds of ActivityManagerService. */
public final class ServerTestBridge {
    public static boolean review(UnfilteredSnapshot snapshot, int uid, String process, ApplicationInfo app) {
        var packages = OwnerPackages.capture(uid, process, app);
        return packages != null && packages.stillMatches(app) && packages.review(snapshot);
    }

    public static boolean unchanged(int uid, String process, ApplicationInfo app, Runnable after) {
        var packages = OwnerPackages.capture(uid, process, app);
        if (packages == null) throw new AssertionError("capture failed");
        after.run();
        return packages.stillMatches(app);
    }
}
