// SPDX-License-Identifier: Apache-2.0
package com.android.server.pm.parsing;

import android.content.pm.ProviderInfo;
import android.os.UserHandle;
import com.android.internal.pm.pkg.component.ParsedProvider;
import com.android.server.pm.pkg.AndroidPackage;
import com.android.server.pm.pkg.PackageStateInternal;
import com.android.server.pm.pkg.PackageUserStateInternal;

/** Offline evaluation only. Invoke on a fresh, fully populated ProviderInfo before returning it. */
final class OwnerRouter {
    static final boolean REVIEW = false;
    private static final String CORE = "com.google.android.gms";
    private static final String ROUTER = CORE + ".chimera.container.router.SingletonComponentRouterProvider";
    private static final String AUTHORITY = "com.google.android.chimera.router.singleton";

    static void project(AndroidPackage pkg, ParsedProvider parsed, PackageUserStateInternal user,
            int userId, PackageStateInternal state, ProviderInfo info) {
        if (userId != UserHandle.USER_SYSTEM || info == null || !ROUTER.equals(info.name)
                || info.flags != ProviderInfo.FLAG_SINGLE_USER) return;
        try {
            if (eligible(pkg, parsed, user, state, info)) {
                // Never touch the shared parsed component, its ApplicationInfo or its permissions.
                info.flags &= ~ProviderInfo.FLAG_SINGLE_USER;
            }
        } catch (RuntimeException unavailable) {
            // No eligible snapshot. Leave the stock metadata and its original checks in place.
        }
    }

    private static boolean eligible(AndroidPackage pkg, ParsedProvider parsed,
            PackageUserStateInternal user, PackageStateInternal state, ProviderInfo info) {
        if (pkg == null || parsed == null || user == null || state == null
                || !CORE.equals(info.packageName) || !CORE.equals(info.processName)
                || !AUTHORITY.equals(info.authority) || info.exported || !info.enabled
                || info.directBootAware || info.isSyncable || info.multiprocess
                || info.grantUriPermissions || info.forceUriPermissions || info.initOrder != 0
                || info.readPermission != null || info.writePermission != null
                || (info.uriPermissionPatterns != null && info.uriPermissionPatterns.length != 0)
                || info.pathPermissions == null || info.pathPermissions.length != 0) return false;

        if (state.getPkg() != pkg || state.getAndroidPackage() != pkg || state.getLastUpdateTime() <= 0
                || state.getUserStates().get(UserHandle.USER_SYSTEM) != user
                || user.isComponentDisabled(ROUTER) || user.isComponentEnabled(ROUTER)
                || !CORE.equals(parsed.getPackageName()) || !CORE.equals(parsed.getProcessName())
                || !ROUTER.equals(parsed.getName()) || !AUTHORITY.equals(parsed.getAuthority())
                || parsed.getFlags() != ProviderInfo.FLAG_SINGLE_USER || parsed.isExported()
                || !parsed.isEnabled() || parsed.isDirectBootAware() || parsed.isSyncable()
                || parsed.isMultiProcess() || parsed.isGrantUriPermissions() || parsed.isForceUriPermissions()
                || parsed.getReadPermission() != null || parsed.getWritePermission() != null
                || parsed.getInitOrder() != 0 || !parsed.getUriPermissionPatterns().isEmpty()
                || !parsed.getPathPermissions().isEmpty()) return false;

        var app = info.applicationInfo;
        if (app == null || app.longVersionCode != 264032035L) return false;
        var identity = OwnerPackages.capture(app.uid, CORE, app);
        if (identity == null || !identity.current(state)) return false;
        boolean found = false;
        for (ParsedProvider other : pkg.getProviders()) {
            if (other == parsed) {
                if (found) return false;
                found = true;
            } else if (ROUTER.equals(other.getName()) || declaresRouter(other.getAuthority())) {
                return false;
            }
        }
        return found;
    }

    private static boolean declaresRouter(String authorities) {
        if (authorities == null || !authorities.contains(AUTHORITY)) return false;
        for (String item : authorities.split(";")) {
            if (AUTHORITY.equals(item)) return true;
        }
        return false;
    }
}
