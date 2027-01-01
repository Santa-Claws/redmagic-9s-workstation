// SPDX-License-Identifier: Apache-2.0
package app.grapheneos.gmscompat;

import android.content.Context;
import android.os.Bundle;
import java.nio.charset.StandardCharsets;

/** Synthetic side channel. The real role and client protocols have no such method. */
final class ProjectionCall {
    static synchronized Bundle read(Context ctx, String checked) {
        Receipt.checkPair(ctx, checked);
        try {
            byte[] config = PinnedHolder.readSnapshot(ctx);
            var c = GmsCompatConfigParser.inspect(new String(config, StandardCharsets.UTF_8));
            Projection.check(c != null && c.forceComponentEnabledSettingsMap.size() == 1);
            var rows = c.forceComponentEnabledSettingsMap.get(Projection.CORE);
            Projection.verifyRows(rows);
            int bits = 0;
            for (int i = 0; i < Projection.SOURCES.size(); i++) {
                if (rows.get(Projection.SOURCES.get(i)) ==
                        android.content.pm.PackageManager.COMPONENT_ENABLED_STATE_DISABLED)
                    bits |= 1 << i;
            }
            Bundle response = new Bundle(1);
            response.putInt("v179.disabled", bits);
            return response;
        } catch (Exception | LinkageError e) {
            throw new SecurityException("RPC_CONFIG");
        }
    }
}
