// SPDX-License-Identifier: Apache-2.0
package com.android.server.ext;

import android.content.pm.ApplicationInfo;
import android.os.Bundle;

import com.android.server.pm.Computer;
import com.android.server.pm.pkg.PackageState;
import com.android.server.pm.pkg.SharedUserApi;

import java.util.Map;

/** Read-only comparison. The extra is confined to the ordinary caller's own package. */
final class OwnerReceipt {
    static final boolean REVIEW = false;
    private static final String KEY = "tiro.review.launch.1";

    private OwnerReceipt() {}

    // Called only after the normal visibility, UID, installation and user checks.
    static void append(Bundle args, Computer pm, int callingUid, String requested, ApplicationInfo app) {
        try {
            if (pm == null || app == null || requested == null || !requested.equals(app.packageName)
                    || (app.flags & ApplicationInfo.FLAG_STOPPED) != 0) return;
            OwnerPackages capture = OwnerPackages.capture(callingUid, requested, app);
            if (capture != null) {
                compare(args, callingUid, requested, app, capture, pm.getPackageStates(),
                        pm.getDisabledSystemPackageStates(), pm.getSharedUsers());
            }
        } catch (RuntimeException unavailable) {
            // Keep the normal result even if a review is impossible.
        }
    }

    private static void compare(Bundle args, int uid, String name, ApplicationInfo app, OwnerPackages capture,
            Map<String, ? extends PackageState> packages, Map<String, ? extends PackageState> disabled,
            Map<String, ? extends SharedUserApi> shared) {
        if (args == null || args.containsKey(KEY) || !capture.reviewMaps(packages, disabled, shared)
                || !capture.stillMatches(app)) return;
        long updated = packages.get(name).getLastUpdateTime();
        if (updated <= 0) return;
        Bundle self = new Bundle(5);
        self.putInt("uid", uid);
        self.putString("name", name);
        self.putLong("version", app.longVersionCode);
        self.putString("base", app.sourceDir);
        self.putLong("updated", updated);
        args.putBundle(KEY, self);
    }
}
