// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.componenttrial;

import java.nio.file.Files;
import java.nio.file.Path;
import static org.redmagicworkstation.componenttrial.Projection.*;

final class Smoke {
    private static void reject(Runnable op) {
        try { op.run(); } catch (SecurityException correct) { return; }
        throw new AssertionError();
    }
    public static void main(String[] args) throws Exception {
        var p = Path.of("179");
        verify(Files.readAllBytes(p));
        var rows = GmsCompatConfigParser.inspect(Files.readString(p)).forceComponentEnabledSettingsMap.get(CORE);
        for (int i = 0; i < SOURCES.size(); i++) {
            String key = SOURCES.get(i);
            rows.remove(key);
            reject(() -> verifyRows(rows));
            rows.put("other", 2);
            reject(() -> verifyRows(rows));
            rows.remove("other");
            rows.put(key, 1);
            reject(() -> verifyRows(rows));
            rows.put(key, 2);
            check(target(i).equals(SELF + ".Run$Slot" + i));
            System.out.println(key);
        }
        rows.put("extra", 2);
        reject(() -> verifyRows(rows));
        reject(() -> target(-1));
        reject(() -> target(SOURCES.size()));
    }
}
