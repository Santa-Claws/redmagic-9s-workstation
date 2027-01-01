// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat.review;

import android.content.Context;
import android.os.Looper;
import com.android.internal.gmscompat.GmsCompatConfig;
import com.android.internal.gmscompat.flags.GmsFlag;
import java.util.Arrays;
import java.util.Map;
import java.util.function.BooleanSupplier;

/** One local comparison after a read. Never retain the configuration or deliver it to a hook. */
final class TypedReview {
    private TypedReview() {}

    record Counts(long revision, int namespaces, int flags, int gservices, int defaults,
            int components, int stubClasses, int stubMethods, int selfChecks, int brokerSets) {}

    private static void require(boolean valid) {
        if (!valid) throw new SecurityException("Unverified configuration comparison");
    }

    // Run after both wire responses agree, before the last independent identity check.
    static Counts read(Context context, String process, BooleanSupplier current, Caps projection) {
        require(current != null && current.getAsBoolean() && context != null && projection != null);
        require(Looper.myLooper() != Looper.getMainLooper());
        require(("com.google.android.gms".equals(process) || "com.android.vending".equals(process))
                && process.equals(context.getPackageName()));
        var result = compare(TypedHolder.readSnapshot(context), projection);
        require(current.getAsBoolean());
        return result;
    }

    private static int sizes(Map<?, ? extends Map<?, ?>> maps) {
        int n = 0;
        for (var map : maps.values()) n += map.size();
        return n;
    }

    private static void check(GmsFlag f, String key, int type, String guard) {
        require(f != null && key.equals(f.name) && f.type == type && f.action == GmsFlag.ACTION_SET
                && f.permissionCheckMode == GmsFlag.PERMISSION_CHECK_MODE_NONE_OF
                && Arrays.equals(guard == null ? null : new String[]{guard}, f.permissions)
                && f.integerArg == 0 && Double.doubleToRawLongBits(f.floatArg) == 0
                && f.bytesArg == null);
    }

    // Only the authenticated local parser can supply the fields absent from the wire.
    private static Counts compare(GmsCompatConfig config, Caps projection) {
        require(config.version == projection.version
                && config.maxGmsCoreVersion == projection.maxGmsCoreVersion
                && config.maxPlayStoreVersion == projection.maxPlayStoreVersion
                && config.spoofSelfPermissionChecks == null
                && projection.forceComponentEnabledSettingsMap.equals(config.forceComponentEnabledSettingsMap)
                && projection.forceDefaultFlagsMap.equals(config.forceDefaultFlagsMap)
                && projection.flags.keySet().equals(config.flags.keySet())
                && config.gservicesFlags != null
                && projection.gservicesFlags.keySet().equals(config.gservicesFlags.keySet()));
        for (var entry : projection.flags.entrySet()) {
            var actual = config.flags.get(entry.getKey());
            require(actual != null && entry.getValue().keySet().equals(actual.keySet()));
            entry.getValue().forEach((key, value) -> {
                GmsFlag flag = actual.get(key);
                check(flag, key, GmsFlag.TYPE_BOOL, value.noneOfPermission());
                require(flag.boolArg == value.value() && flag.stringArg == null);
            });
        }
        projection.gservicesFlags.forEach((key, value) -> {
            GmsFlag flag = config.gservicesFlags.get(key);
            check(flag, key, GmsFlag.TYPE_STRING, null);
            require(!flag.boolArg && value.equals(flag.stringArg));
        });

        int self = 0;
        for (var checks : config.spoofSelfPermissionChecksMap.values()) self += checks.size();
        int defaults = 0;
        for (var values : config.forceDefaultFlagsMap.values()) defaults += values.size();
        return new Counts(config.version, config.flags.size(), sizes(config.flags),
                config.gservicesFlags.size(), defaults, sizes(config.forceComponentEnabledSettingsMap),
                config.stubs.size(), sizes(config.stubs), self, config.gmsServiceBrokerPermissionBypasses.size());
    }
}
