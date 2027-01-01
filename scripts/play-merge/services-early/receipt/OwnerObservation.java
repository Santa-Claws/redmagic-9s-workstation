// SPDX-License-Identifier: Apache-2.0
package android.app;

import android.content.pm.ApplicationInfo;
import android.os.Bundle;

/** A comparison of two system replies, never a transferable credential or permission. */
final class OwnerObservation {
    private static final String KEY = "tiro.review.launch.1";
    private final EarlyLaunch start;
    private final long updated;

    private OwnerObservation(EarlyLaunch start, long updated) {
        this.start = start;
        this.updated = updated;
    }

    long updated() {
        return updated;
    }

    private static long check(Bundle args, int uid, String name, ApplicationInfo app) {
        if (args == null || app == null || name == null || !OwnerSnapshot.local(uid, name, app, app)) return 0;
        Bundle item = args.getBundle(KEY);
        if (item == null || item.size() != 5 || item.getInt("uid", -1) != uid
                || !name.equals(item.getString("name"))
                || item.getLong("version", -1L) != app.longVersionCode
                || !app.sourceDir.equals(item.getString("base"))) return 0;
        return item.getLong("updated", 0);
    }

    static OwnerObservation begin(EarlyLaunch start, Bundle reply, ApplicationInfo app,
            int uid, String name) {
        if (start == null) return null;
        try {
            if (!start.describes(app, uid, name)) return null;
            long stamp = check(reply, uid, name, app);
            return stamp > 0 ? new OwnerObservation(start, stamp) : null;
        } catch (RuntimeException unavailable) {
            return null;
        }
    }

    boolean same(Bundle reply, ActivityThread.AppBindData data, ApplicationInfo loaded,
            int uid, int user, String name, boolean initial) {
        try {
            return start.matches(data, loaded, uid, user, name, initial)
                    && updated == check(reply, uid, name, loaded);
        } catch (RuntimeException unavailable) {
            return false;
        }
    }
}
