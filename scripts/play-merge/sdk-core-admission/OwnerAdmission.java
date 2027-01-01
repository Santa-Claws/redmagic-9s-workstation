// SPDX-License-Identifier: Apache-2.0
package com.android.server.pm.parsing;

import android.content.ComponentName;
import android.content.pm.ApplicationInfo;
import android.content.pm.ProviderInfo;
import android.os.UserHandle;
import com.android.server.pm.Computer;
import com.android.server.pm.pkg.PackageState;
import com.android.server.pm.pkg.PackageStateInternal;

/** Additional read-only check just before creating a Core observation on the same Computer. */
final class OwnerAdmission {
    private static final String CORE = "com.google.android.gms";
    private static final String ROUTER = CORE + ".chimera.container.router.SingletonComponentRouterProvider";
    private static final String AUTHORITY = "com.google.android.chimera.router.singleton";

    static boolean consistent(Computer pm, String name, ApplicationInfo app, OwnerPackages capture,
            PackageState state, long updated) {
        if (!CORE.equals(name)) return true;
        // Exceptions are handled by the existing outer append guard. Never retry under another UID.
        var p = pm.getProviderInfo(new ComponentName(CORE, ROUTER), 0L, UserHandle.USER_SYSTEM);
        return p != null && ROUTER.equals(p.name) && CORE.equals(p.packageName)
                && CORE.equals(p.processName) && AUTHORITY.equals(p.authority) && p.flags == 0
                && p.splitName == null
                && capture.stillMatches(p.applicationInfo)
                && p.applicationInfo.longVersionCode == 264032035L
                && (p.applicationInfo.flags & ApplicationInfo.FLAG_STOPPED) == 0
                && capture.stillMatches(app) && (app.flags & ApplicationInfo.FLAG_STOPPED) == 0
                && state.getLastUpdateTime() == updated && capture.current(state)
                && state instanceof PackageStateInternal current && projected(current, p);
    }

    private static boolean projected(PackageStateInternal state, ProviderInfo p) {
        // A zero flag on the returned record alone cannot prove projection. Require the original
        // single-user declaration as well as the exact current component and user predicates.
        var pkg = state.getPkg();
        var user = state.getUserStates().get(UserHandle.USER_SYSTEM);
        if (pkg == null || user == null) return false;
        for (var parsed : pkg.getProviders()) {
            if (ROUTER.equals(parsed.getName())) return OwnerRouter.eligible(pkg, parsed, user, state, p);
        }
        return false;
    }
}
