// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holderparser;

import android.os.Build;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.List;
import java.util.Set;

final class Probe {
    private static final String CORE = "com.google.android.gms";

    static String test(byte[] verified) {
        if (Build.VERSION.SDK_INT != 36) return "FAIL_SDK";
        String text = new String(verified, StandardCharsets.UTF_8);
        var c = GmsCompatConfigParser.inspect(text);
        if (c == null) return "FAIL_STRICT";
        if (c.maxGmsCoreVersion != 245099999 || c.maxPlayStoreVersion != 84459999) return "FAIL_CAPS";
        var contacts = c.flags.get(CORE + ".people")
                .get("AccountCategoriesFeature__use_cp2_sim_account_settings");
        var added = c.flags.get(CORE + ".octarine").get("45823215");
        if (c.flags.size() != 21 || c.flags.values().stream().mapToInt(m -> m.size()).sum() != 33
                || c.gservicesFlags.size() != 2
                || contacts.permissionCheckMode != GmsFlag.PERMISSION_CHECK_MODE_NONE_OF
                || !Arrays.equals(contacts.permissions, new String[]{"android.permission.READ_CONTACTS"})
                || contacts.type != GmsFlag.TYPE_BOOL || contacts.boolArg
                || added.type != GmsFlag.TYPE_BOOL || added.boolArg) return "FAIL_FLAGS";
        if (c.stubs.size() != 37 || c.stubs.values().stream().mapToInt(m -> m.size()).sum() != 109
                || c.stubs.get("android.telephony.SmsManager").get("injectSmsPdu").type != StubDef.VOID
                || c.stubs.get("android.app.role.RoleManager").get("getRoleHolders").type != StubDef.EMPTY_LIST)
            return "FAIL_METHODS";
        if (!c.spoofSelfPermissionChecksMap.get(CORE).equals(List.of("android.permission.ACCESS_MEDIA_LOCATION"))
                || c.gmsServiceBrokerPermissionBypasses.size() != 1
                || !c.gmsServiceBrokerPermissionBypasses.get(25).equals(Set.of("android.permission.READ_PHONE_STATE"))
                || !c.forceDefaultFlagsMap.get(CORE + ".fido").equals(List.of(".+"))
                || c.forceComponentEnabledSettingsMap.get(CORE).size() != 6
                || c.forceComponentEnabledSettingsMap.get(CORE)
                   .get(CORE + ".gestureexchange.service.GestureExchangeService") != 2)
            return "FAIL_ROWS";
        for (String damaged : List.of(
                text.replace("injectSmsPdu void", "missingHostProbe void"),
                text.replace("ACCESS_MEDIA_LOCATION", "MISSING_HOST_PERMISSION"),
                text.replace("45823215 false", "45823215 unknown_action"),
                text.replace("disable " + CORE + ".gestureexchange", "bad_mode " + CORE + ".gestureexchange"),
                text.replace("[[versionMap]]", "[[unknownSection]]"),
                text.replace("45823215 false", "45823215 perms-unknown android.permission.READ_CONTACTS false"))) {
            if (text.equals(damaged) || GmsCompatConfigParser.inspect(damaged) != null) return "FAIL_CONTROL";
        }
        return "PASS";
    }
}
