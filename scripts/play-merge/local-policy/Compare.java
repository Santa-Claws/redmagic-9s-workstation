package com.android.internal.gmscompat;

import android.content.Context;
import app.grapheneos.gmscompat.GmsCompatConfigParser;
import com.android.internal.gmscompat.flags.GmsFlag;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Map;
import java.util.Objects;
import java.util.function.Consumer;

final class Compare {
    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("policy mismatch");
    }

    private static int flags(Map<String, GmsFlag> expected, Map<String, GmsFlag> actual) {
        check(expected.keySet().equals(actual.keySet()));
        for (var pair : expected.entrySet()) {
            GmsFlag a = pair.getValue(), b = actual.get(pair.getKey());
            check(a != b && Objects.equals(a.name, b.name) && a.type == b.type && a.action == b.action
                    && a.boolArg == b.boolArg && a.integerArg == b.integerArg
                    && Double.compare(a.floatArg, b.floatArg) == 0 && Objects.equals(a.stringArg, b.stringArg)
                    && Arrays.equals(a.bytesArg, b.bytesArg) && a.permissionCheckMode == b.permissionCheckMode
                    && Arrays.equals(a.permissions, b.permissions));
        }
        return actual.size();
    }

    private static void verify(GmsCompatConfig c, GmsCompatConfig r) {
        check(c != r && c.version == r.version && c.maxGmsCoreVersion == r.maxGmsCoreVersion
                && c.maxPlayStoreVersion == r.maxPlayStoreVersion);
        check(c.flags.keySet().equals(r.flags.keySet()) && r.flags.size() == 17);
        int count = 0;
        for (var pair : c.flags.entrySet()) count += flags(pair.getValue(), r.flags.get(pair.getKey()));
        check(count == 27 && flags(c.gservicesFlags, r.gservicesFlags) == 2);
        check(c.stubs.keySet().equals(r.stubs.keySet()) && r.stubs.size() == 34);
        int[] kinds = new int[19];
        int stubs = 0;
        for (var cls : c.stubs.entrySet()) {
            var table = r.stubs.get(cls.getKey());
            check(table.keySet().equals(cls.getValue().keySet()));
            for (var row : cls.getValue().entrySet()) {
                StubDef a = row.getValue(), b = table.get(row.getKey());
                check(a != b && a.type == b.type && a.integerVal == b.integerVal
                        && Double.compare(a.doubleVal, b.doubleVal) == 0 && Objects.equals(a.stringVal, b.stringVal));
                ++stubs;
                ++kinds[b.type];
            }
        }
        check(Arrays.equals(kinds, new int[] {27, 11, 12, 2, 0, 1, 0, 1, 12, 2, 16, 0, 9, 0, 0, 0, 2, 1, 9}));
        check(stubs == 105 && c.forceDefaultFlagsMap.equals(r.forceDefaultFlagsMap)
                && c.forceComponentEnabledSettingsMap.equals(r.forceComponentEnabledSettingsMap));
        check(r.spoofSelfPermissionChecks.isEmpty() && r.spoofSelfPermissionChecksMap.isEmpty()
                && r.gmsServiceBrokerPermissionBypasses.size() == 0);
        for (var permissions : c.spoofSelfPermissionChecksMap.values()) {
            for (String p : permissions) check(!r.shouldSpoofSelfPermissionCheck(p));
        }
        check(!r.shouldSpoofSelfPermissionCheck("android.permission.READ_CONTACTS"));
    }

    private static void reject(GmsCompatConfig ref, Consumer<GmsCompatConfig> mutation) {
        var altered = ReviewedPolicy.build("com.google.android.gms");
        mutation.accept(altered);
        try {
            verify(ref, altered);
        } catch (AssertionError expected) {
            return;
        }
        throw new AssertionError("comparison missed mutation");
    }

    public static void main(String[] args) throws Exception {
        var from = ReviewedPolicy.class.getProtectionDomain().getCodeSource().getLocation().toURI();
        check(Path.of(from).toRealPath().equals(Path.of(args[1]).toRealPath()));
        GmsCompatConfig c = GmsCompatConfigParser.exec(new Context(Files.readAllBytes(Path.of(args[0]))));
        var core = ReviewedPolicy.build("com.google.android.gms");
        var store = ReviewedPolicy.build("com.android.vending");
        verify(c, core);
        verify(c, store);
        reject(c, x -> ++x.version);
        reject(c, x -> ++x.maxGmsCoreVersion);
        reject(c, x -> ++x.maxPlayStoreVersion);
        reject(c, x -> x.flags.clear());
        reject(c, x -> x.gservicesFlags.values().iterator().next().stringArg = "changed");
        reject(c, x -> ++x.stubs.values().iterator().next().values().iterator().next().type);
        reject(c, x -> x.forceDefaultFlagsMap.clear());
        reject(c, x -> x.forceComponentEnabledSettingsMap.clear());
        reject(c, x -> x.spoofSelfPermissionChecks.add("example"));
        reject(c, x -> x.spoofSelfPermissionChecksMap.putAll(c.spoofSelfPermissionChecksMap));
        reject(c, x -> x.gmsServiceBrokerPermissionBypasses.put(1, null));
        // Prove that a consumer cannot corrupt either a different target or its next read.
        for (var table : core.flags.values()) {
            for (var flag : table.values()) {
                flag.name = "changed";
                if (flag.permissions != null) Arrays.fill(flag.permissions, "changed");
            }
            table.clear();
        }
        core.gservicesFlags.clear();
        core.stubs.values().forEach(Map::clear);
        core.forceDefaultFlagsMap.values().forEach(java.util.List::clear);
        core.forceComponentEnabledSettingsMap.values().forEach(Map::clear);
        core.spoofSelfPermissionChecks.add("example");
        verify(c, store);
        verify(c, ReviewedPolicy.build("com.google.android.gms"));
        for (String target : new String[] {null, "", "android", "com.google.android.gms:foo",
                "com.android.vending ", "com.google.android.gsf", "com.google.android.projection.gearhead"}) {
            try {
                ReviewedPolicy.build(target);
                throw new AssertionError("unexpected target accepted");
            } catch (SecurityException expected) {}
        }
        System.out.println("Policy fields match 29 flags, 105 stubs, defaults and components. "
                + "Permission overrides absent. Independent instances, 11 mutation checks and 7 target rejections passed.");
    }
}
