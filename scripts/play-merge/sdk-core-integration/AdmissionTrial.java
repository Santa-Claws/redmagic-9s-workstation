// SPDX-License-Identifier: Apache-2.0
package com.android.server.pm.parsing;

import android.content.ComponentName;
import android.content.pm.ProviderInfo;
import com.android.server.pm.pkg.PackageStateInternal;

/** Only the two PM replies are injected. Neither call crosses Binder. */
public final class AdmissionTrial {
    private ProviderInfo byName, byAuthority;
    private int step;

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError();
    }

    ProviderInfo getProviderInfo(ComponentName name, long flags, int user) {
        check(step++ == 0 && flags == 0 && user == 0);
        check(name.equals(new ComponentName("com.google.android.gms",
                "com.google.android.gms.chimera.container.router.SingletonComponentRouterProvider")));
        return byName;
    }

    ProviderInfo resolveContentProvider(String authority, long flags, int user, int uid) {
        check(step++ == 1 && flags == 0 && user == 0 && uid == byName.applicationInfo.uid);
        check(authority.equals(byName.authority));
        return byAuthority;
    }

    public static void run(PackageStateInternal state, ProviderInfo local, ProviderInfo stock,
            PackageStateInternal stopped) {
        var app = local.applicationInfo;
        var capture = OwnerPackages.capture(app.uid, app.processName, app);
        check(capture != null);
        for (int i = 0; i < 8; i++) {
            var pm = new AdmissionTrial();
            pm.byName = i == 1 ? stock : i == 2 ? null : local;
            pm.byAuthority = i == 3 ? stock : i == 4 ? null : new ProviderInfo(local);
            if (i == 7) pm.byAuthority.exported = true;
            boolean result = OwnerAdmission.consistent(pm, app.packageName, app,
                    capture, i == 5 ? stopped : state, i == 6 ? 31L : 30L);
            check(result == (i == 0));
            check(pm.step == (i == 0 || i == 3 || i == 4 || i == 7 ? 2 : 1));
        }
        System.out.println("ADMISSION ARM 8");
    }
}
