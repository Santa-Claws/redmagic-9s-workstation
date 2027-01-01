// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.componenttrial;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.Set;
import static android.content.pm.PackageManager.COMPONENT_ENABLED_STATE_DISABLED;

final class Projection {
    static final String SELF = "org.redmagicworkstation.componenttrial";
    static final String CORE = "com.google.android.gms";
    static final List<String> SOURCES = List.of(
            CORE + ".gestureexchange.service.GestureExchangeService",
            CORE + ".homegraph.PersistentListenerService",
            CORE + ".update.SystemUpdateGcmTaskService",
            CORE + ".update.SystemUpdatePersistentListenerService",
            CORE + ".update.SystemUpdateService",
            CORE + ".update.UpdateJobService");

    static void check(boolean ok) {
        if (!ok) throw new SecurityException();
    }

    static void verify(byte[] verified) {
        var c = GmsCompatConfigParser.inspect(new String(verified, StandardCharsets.UTF_8));
        check(c != null && c.forceComponentEnabledSettingsMap.keySet().equals(Set.of(CORE)));
        verifyRows(c.forceComponentEnabledSettingsMap.get(CORE));
    }

    static void verifyRows(Map<String, Integer> rows) {
        check(rows.size() == SOURCES.size());
        for (String key : SOURCES) check(Integer.valueOf(COMPONENT_ENABLED_STATE_DISABLED).equals(rows.get(key)));
    }

    static String target(int index) {
        check(index >= 0 && index < SOURCES.size());
        // The only destination names are local classes. Never pass a source name to Android.
        return SELF + ".Run$Slot" + index;
    }
}
