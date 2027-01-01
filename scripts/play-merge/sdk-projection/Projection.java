// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat;

import android.util.ArrayMap;
import android.util.ArraySet;
import com.android.internal.gmscompat.flags.GmsFlag;
import java.util.ArrayList;

/** Host-only representation check. Never publish this partial config to GmsHooks. */
final class Projection {
    private Projection() {}

    static GmsCompatConfig fromWord(long word) {
        Caps data = Caps.decode(word);
        GmsCompatConfig c = new GmsCompatConfig();
        // CREATOR normally derives this field. No permission exceptions in this projection.
        c.spoofSelfPermissionChecks = new ArraySet<>();
        c.version = data.version;
        c.maxGmsCoreVersion = data.maxGmsCoreVersion;
        c.maxPlayStoreVersion = data.maxPlayStoreVersion;
        data.flags.forEach((namespace, flags) -> flags.forEach((name, value) -> {
            GmsFlag f = new GmsFlag(name);
            f.type = GmsFlag.TYPE_BOOL;
            f.action = GmsFlag.ACTION_SET;
            f.boolArg = value.value();
            String permission = value.noneOfPermission();
            if (permission != null) {
                if (!permission.equals("android.permission.ACCESS_COARSE_LOCATION")
                        && !permission.equals("android.permission.READ_CONTACTS")) {
                    throw new SecurityException("Unsupported condition");
                }
                f.permissionCheckMode = GmsFlag.PERMISSION_CHECK_MODE_NONE_OF;
                f.permissions = new String[]{permission};
            }
            c.addFlag(namespace, f);
        }));
        data.gservicesFlags.forEach(c::addGservicesFlag);
        data.forceDefaultFlagsMap.forEach((ns, patterns) ->
                c.forceDefaultFlagsMap.put(ns, new ArrayList<>(patterns)));
        data.forceComponentEnabledSettingsMap.forEach((pkg, settings) -> {
            ArrayMap<String, Integer> copy = new ArrayMap<>();
            settings.forEach(copy::put);
            c.forceComponentEnabledSettingsMap.put(pkg, copy);
        });
        return c;
    }
}
