// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.firststart;

import android.app.Application;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.util.Log;

public final class Sample extends Application {
    @Override
    public void onCreate() {
        super.onCreate();
        sample(false);
    }

    private static boolean stopped(ApplicationInfo info) {
        return (info.flags & ApplicationInfo.FLAG_STOPPED) != 0;
    }

    void sample(boolean activity) {
        boolean loaded = stopped(getApplicationInfo());
        String phase = activity ? "ACTIVITY" : "APP";
        try {
            // Use different SDK query caches. Neither guarantees a new Binder transaction.
            PackageManager pm = getPackageManager();
            ApplicationInfo current = activity
                    ? pm.getPackageInfo(getPackageName(), PackageManager.PackageInfoFlags.of(0))
                            .applicationInfo
                    : pm.getApplicationInfo(getPackageName(), PackageManager.ApplicationInfoFlags.of(0));
            if (current != null && getPackageName().equals(current.packageName)) {
                Log.i("FIRST_START", phase + " loaded=" + loaded + " pm=" + stopped(current));
                return;
            }
        } catch (PackageManager.NameNotFoundException | RuntimeException unavailable) {
            // Omit exception details and never map a failed lookup to a cleared flag.
        }
        Log.i("FIRST_START", phase + " available=false");
    }
}
