// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat.review;

import android.content.Context;
import android.content.pm.PackageManager;
import java.util.HashMap;
import java.util.Map;

/** In-memory comparison only. No registration, publishing, logging or settings access. */
final class StartupFlags {
    private static final String CORE = "com.google.android.gms";
    private static final String COARSE = "android.permission.ACCESS_COARSE_LOCATION";
    private static final String CONTACTS = "android.permission.READ_CONTACTS";

    final Map<String, String> gservices;
    final Map<String, Map<String, Boolean>> phenotype;

    private StartupFlags(Caps caps, Map<String, Boolean> grants) {
        gservices = Map.copyOf(caps.gservicesFlags);
        var groups = new HashMap<String, Map<String, Boolean>>();
        caps.flags.forEach((namespace, flags) -> {
            var values = new HashMap<String, Boolean>();
            flags.forEach((name, flag) -> {
                String guard = flag.noneOfPermission();
                if (guard == null || Boolean.FALSE.equals(grants.get(guard))) {
                    values.put(name, flag.value());
                } else if (!grants.containsKey(guard)) {
                    throw new SecurityException("Unknown permission condition");
                }
            });
            // The framework emits even empty namespaces.
            groups.put(namespace, Map.copyOf(values));
        });
        phenotype = Map.copyOf(groups);
    }

    private static boolean granted(Context ctx, String name) {
        return switch (ctx.checkSelfPermission(name)) {
            case PackageManager.PERMISSION_GRANTED -> true;
            case PackageManager.PERMISSION_DENIED -> false;
            default -> throw new SecurityException("Unknown permission result");
        };
    }

    private static Map<String, Boolean> permissions(Context ctx) {
        return Map.of(COARSE, granted(ctx, COARSE), CONTACTS, granted(ctx, CONTACTS));
    }

    // Only the existing review listener may supply the checked process and result.
    // Neither a match nor the self-permission snapshot constitutes authorization.
    static StartupFlags preview(Context ctx, String process, ReviewSession.Result result, Caps caps) {
        if (result != ReviewSession.Result.MATCH || caps == null || ctx == null
                || !CORE.equals(process) || !CORE.equals(ctx.getPackageName())) {
            throw new SecurityException("Missing Core review");
        }
        Caps expected = Caps.decode(0x696e7fd320000021L);
        if (!expected.flags.equals(caps.flags) || !expected.gservicesFlags.equals(caps.gservicesFlags)) {
            throw new SecurityException("Unreviewed values");
        }
        var grants = permissions(ctx);
        var plan = new StartupFlags(caps, grants);
        if (!grants.equals(permissions(ctx))) throw new SecurityException("Permissions changed");
        return plan;
    }
}
