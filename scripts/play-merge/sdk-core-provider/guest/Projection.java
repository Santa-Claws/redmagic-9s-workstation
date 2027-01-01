// SPDX-License-Identifier: Apache-2.0
package com.android.server.pm;

import static com.android.server.pm.Cluster.*;

import android.content.pm.PackageManager;
import android.content.pm.ProviderInfo;
import android.os.Parcel;
import com.android.server.pm.parsing.PackageInfoTrial;
import com.android.server.pm.parsing.PackageInfoUtils;
import com.android.server.pm.parsing.StockResolver;
import com.android.server.pm.parsing.TrialResolver;
import java.util.Arrays;
import java.util.List;
import java.util.Set;

/** A separate DEX for the historical Owner projection. No package manager or app process is started. */
final class Projection {
    private static final long QUERY = PackageManager.GET_PROVIDERS
            | PackageManager.MATCH_DIRECT_BOOT_UNAWARE;
    private static final int SINGLE = ProviderInfo.FLAG_SINGLE_USER;

    private static byte[] wire(ProviderInfo provider) {
        var p = Parcel.obtain();
        // In this single-threaded fixture only, compare at the same creation instant.
        // ApplicationInfo() reads uptime on every independent generation. Restore in all cases.
        var app = provider.applicationInfo;
        long time = app.createTimestamp;
        try {
            app.createTimestamp = 0;
            provider.writeToParcel(p, 0);
            return p.marshall();
        } finally {
            app.createTimestamp = time;
            p.recycle();
        }
    }

    private static ProviderInfo compare(ProviderInfo before, ProviderInfo after) {
        check(before != null && after != null && before != after);
        if (!ROUTER.equals(before.name)) {
            check(Arrays.equals(wire(before), wire(after)));
            return null;
        }
        provider(before);
        check(after.flags == 0 && !after.exported && !after.grantUriPermissions);
        // Compare identical stages. Decoding and re-encoding may normalize unrelated fields.
        byte[] expected = wire(before);
        byte[] received = wire(after);
        check(expected.length == received.length);
        // ProviderInfo writes flags as the penultimate native int, followed by isSyncable.
        int offset = expected.length - 8;
        for (int i = 0; i < expected.length; i++) {
            int shift = (i - offset) * 8;
            int mask = shift >= 0 && shift < 32 ? (SINGLE >>> shift) & 255 : 0;
            if (((expected[i] ^ received[i]) & 255) != mask) {
                throw new AssertionError("provider wire offset " + i + " of " + expected.length);
            }
        }
        var a = decode(expected);
        var b = decode(received);
        provider(a);
        check(a.applicationInfo.createTimestamp == 0 && b.applicationInfo.createTimestamp == 0);
        check(b.flags == 0);
        b.flags = SINGLE;
        check(Arrays.equals(wire(a), wire(b)));
        check(after.flags == 0 && before.flags == SINGLE);
        return after;
    }

    private static ProviderInfo decode(byte[] data) {
        var p = Parcel.obtain();
        try {
            p.unmarshall(data, 0, data.length);
            p.setDataPosition(0);
            var copy = ProviderInfo.CREATOR.createFromParcel(p);
            check(p.dataAvail() == 0);
            return copy;
        } finally {
            p.recycle();
        }
    }

    private static int lists(List<ProviderInfo> before, List<ProviderInfo> after,
            TrialResolver trial) {
        check(before.size() == after.size() && !before.isEmpty());
        int changed = 0;
        for (int i = 0; i < before.size(); i++) {
            ProviderInfo local = compare(before.get(i), after.get(i));
            if (local != null) {
                check(trial.local(local));
                changed++;
            }
        }
        check(changed == 1);
        return before.size();
    }

    static void test(PackageSetting state) {
        var parsed = state.getPkg();
        state.setLongVersionCode(parsed.getLongVersionCode())
                .setLeavingSharedUser(parsed.isLeavingSharedUser()).setLastUpdateTime(30);
        var live = state.getOrCreateUserState(0);
        live.setInstalled(true).setNotLaunched(false).setStopped(false);
        state.getOrCreateUserState(10).setInstalled(true).setNotLaunched(false).setStopped(false);
        var current = state.snapshot();
        check(current != state && current.getPkg() == parsed);
        var user = current.getUserStateOrDefault(0);
        var stock = new StockResolver(current);
        var trial = new TrialResolver(current);
        var original = stock.direct(AUTHORITY, QUERY, 0);
        provider(original);
        try {
            stock.local(original);
            throw new AssertionError("unexpected singleton result");
        } catch (SecurityException expected) {
            check(expected.getMessage().contains("INTERACT_ACROSS_USERS"));
        }
        System.out.println("ROUTER STOCK DENIED");
        var previous = compare(original, trial.direct(AUTHORITY, QUERY, 0));
        check(trial.local(previous));
        check(trial.direct(AUTHORITY, QUERY, 10).flags == SINGLE);
        check(trial.direct(AUTHORITY + ".other", QUERY, 0) == null);
        check(trial.process(CORE, null, UID + 1, QUERY, 0) == null);
        check(trial.process(CORE, null, UID, QUERY, 12) == null);
        System.out.println("ROUTER OWNER ONLY");
        int count = lists(stock.process(CORE, null, UID, QUERY, 0),
                trial.process(CORE, null, UID, QUERY, 0), trial);
        System.out.println("ROUTER PROCESS " + count);
        var before = PackageInfoUtils.generate(parsed, null, QUERY, 1, 2, Set.of(), Set.of(), user, 0, current);
        var after = PackageInfoTrial.generate(parsed, null, QUERY, 1, 2, Set.of(), Set.of(), user, 0, current);
        check(lists(Arrays.asList(before.providers), Arrays.asList(after.providers), trial) == 42);
        var locked = PackageInfoTrial.generate(parsed, null, PackageManager.GET_PROVIDERS
                | PackageManager.MATCH_DIRECT_BOOT_AWARE, 1, 2, Set.of(), Set.of(), user, 0, current);
        check(locked.providers == null ||
                Arrays.stream(locked.providers).noneMatch(pi -> ROUTER.equals(pi.name)));
        System.out.println("ROUTER PACKAGE 42");
        live.setStopped(true);
        var stopped = state.snapshot();
        check(stopped != current && stopped.getUserStateOrDefault(0).isStopped());
        check(!current.getUserStateOrDefault(0).isStopped());
        trial.replace(stopped);
        provider(trial.direct(AUTHORITY, QUERY, 0));
        check(previous.flags == 0 && original.flags == SINGLE);
        check(new TrialResolver(current).direct(AUTHORITY, QUERY, 0).flags == 0);
        live.setStopped(false);
        check(state.disableComponentLPw(ROUTER, 0));
        var disabled = state.snapshot();
        trial.replace(disabled);
        // Like stock, direct construction retains metadata. Enumeration filters disabled entries.
        provider(new StockResolver(disabled).direct(AUTHORITY, QUERY, 0));
        provider(trial.direct(AUTHORITY, QUERY, 0));
        var hidden = PackageInfoTrial.generate(parsed, null, QUERY, 1, 2, Set.of(), Set.of(),
                disabled.getUserStateOrDefault(0), 0, disabled);
        check(hidden.providers != null &&
                Arrays.stream(hidden.providers).noneMatch(pi -> ROUTER.equals(pi.name)));
        check(state.restoreComponentLPw(ROUTER, 0));
        trial.replace(state.snapshot());
        check(trial.direct(AUTHORITY, QUERY, 0).flags == 0);
        state.setLongVersionCode(parsed.getLongVersionCode() + (1L << 32));
        trial.replace(state.snapshot());
        provider(trial.direct(AUTHORITY, QUERY, 0));
        check(previous.flags == 0 && original.flags == SINGLE);
        System.out.println("ROUTER SNAPSHOTS OK");
    }
}
