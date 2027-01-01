// SPDX-License-Identifier: Apache-2.0
package com.android.server.am;

import android.content.pm.ApplicationInfo;
import android.util.ArrayMap;

import com.android.server.am.OwnerInstallReview.Finding;
import com.android.server.am.OwnerInstallReview.Policy;
import com.android.server.pm.Computer;
import com.android.server.pm.pkg.PackageStateInternal;
import com.android.server.pm.pkg.SharedUserApi;

import java.lang.reflect.Proxy;

/** In-process test boundary. No real Computer, caller, user service or AppOps service. */
public final class SourceBridge implements OwnerInstallReview.State {
    private final ArrayMap<String, PackageStateInternal> live = new ArrayMap<>();
    private final ArrayMap<String, PackageStateInternal> disabled = new ArrayMap<>();
    private final ArrayMap<String, SharedUserApi> shared = new ArrayMap<>();
    private final PackageStateInternal parsed;
    private final int uid;
    private final ApplicationInfo app;
    private int version = 42;
    private int lookup;
    private boolean hidden;
    private boolean instant;
    private boolean closed;
    private int retireAt;
    private int replacePolicyAt;
    private int snapshots;
    private Computer current;
    private Policy token;
    private OwnerInstallReview record;

    private static void check(boolean value, String reason) {
        if (!value) throw new AssertionError(reason);
    }

    private Computer create() {
        return (Computer) Proxy.newProxyInstance(Computer.class.getClassLoader(),
                new Class<?>[]{Computer.class}, (proxy, method, args) -> switch (method.getName()) {
                    case "getVersion" -> version;
                    case "getPackageStates" -> live;
                    case "getDisabledSystemPackageStates" -> disabled;
                    case "getSharedUsers" -> shared;
                    case "getPackageStateFiltered" -> {
                        check((int) args[1] == uid && (int) args[2] == 0, "wrong filter");
                        yield hidden ? null : live.get((String) args[0]);
                    }
                    case "getPackageUidInternal" -> {
                        check(app.packageName.equals(args[0]) && (long) args[1] == 0L
                                && (int) args[2] == 0 && (int) args[3] == uid, "wrong UID query");
                        yield lookup;
                    }
                    case "isInstantAppInternal" -> {
                        check(app.packageName.equals(args[0]) && (int) args[1] == 0
                                && (int) args[2] == android.os.Process.SYSTEM_UID, "wrong instant query");
                        yield instant;
                    }
                    default -> throw new AssertionError("unexpected PM call " + method.getName());
                });
    }

    @Override public Computer snapshot() {
        if (closed) throw new IllegalStateException("closed");
        if (++snapshots == retireAt) current = create();
        if (snapshots == replacePolicyAt) token = trusted(true);
        return current;
    }

    @Override public Policy policy() { return token; }
    private Policy trusted(boolean allow) {
        return new Policy(uid, true, true, true, true, true, false, allow);
    }

    private SourceBridge(PackageStateInternal item, ApplicationInfo info) {
        parsed = item;
        uid = item.getAppId();
        app = info;
        lookup = uid;
        live.put(item.getPackageName(), item);
        token = trusted(true);
        current = create();
    }

    private void stale() {
        check(record.observe(this, uid, app) == Finding.STALE, "expected stale");
    }

    private void refused() {
        check(OwnerInstallReview.inspect(this, uid, app) == null, "unexpected evidence");
    }

    private void run() {
        String[] shuffled = app.splitSourceDirs.clone();
        // The two empty feature APKs have identical lengths. Order and hashes still matter.
        String feature = shuffled[2];
        shuffled[2] = shuffled[4];
        shuffled[4] = feature;
        try {
            check(!OwnerInstallReview.measured(app.sourceDir, shuffled), "wrong split accepted");
        } catch (Exception invalid) {
            throw new AssertionError("measurement unavailable", invalid);
        }
        record = OwnerInstallReview.inspect(this, uid, app);
        check(record != null, "expected measured package");
        check(record.observe(this, uid, app) == Finding.MISSING_DECLARATION, "declared");
        for (int other : new int[]{0, 1000, 2000, uid + 1, uid + 100000}) {
            check(record.observe(this, other, app) == Finding.STALE, "wrong caller");
            check(OwnerInstallReview.inspect(this, other, app) == null, "wrong initial caller");
        }
        var first = token;
        for (Policy bad : new Policy[]{null, trusted(false),
                new Policy(uid, false, true, true, true, true, false, true),
                new Policy(uid, true, false, true, true, true, false, true),
                new Policy(uid, true, true, false, true, true, false, true),
                new Policy(uid, true, true, true, false, true, false, true),
                new Policy(uid, true, true, true, true, false, false, true),
                new Policy(uid, true, true, true, true, true, true, true)}) {
            token = bad;
            stale();
            if (bad == null || bad.trustedSource()) refused();
        }
        token = trusted(true);
        check(first.equals(token) && first != token, "missing ABA control");
        stale();
        token = first;
        var still = current;
        ++version; stale(); --version;
        current = create(); stale(); current = still;
        lookup++; stale(); lookup--;
        hidden = true; stale(); refused(); hidden = false;
        instant = true; stale(); instant = false;
        closed = true; stale(); closed = false;
        disabled.put(app.packageName, parsed); stale(); disabled.clear();
        live.clear(); stale(); live.put(app.packageName, parsed);
        var old = app.splitSourceDirs[0];
        app.splitSourceDirs[0] = app.splitSourceDirs[1]; stale(); app.splitSourceDirs[0] = old;
        check(record.observe(this, uid, app) == Finding.MISSING_DECLARATION, "lost control");
        snapshots = 0;
        replacePolicyAt = 2;
        stale(); // replace the policy during the final PM read
        token = first;
        snapshots = 0;
        replacePolicyAt = 0;
        retireAt = 2;
        stale(); // replace after the first read while observing
        snapshots = 0;
        retireAt = 3;
        refused(); // replace after hashing
        token = trusted(false);
        var cold = OwnerInstallReview.inspect(this, uid, app);
        check(cold != null && cold.observe(this, uid, app) == Finding.MISSING_DECLARATION,
                "an untrusted source must still lack the declaration");
    }

    public static void run(PackageStateInternal item, ApplicationInfo info) {
        new SourceBridge(item, info).run();
    }
}
