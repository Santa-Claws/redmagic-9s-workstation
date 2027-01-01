// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holderparser;

import android.content.Context;
import android.content.pm.PackageManager;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

final class Batch {
    public static void main(String[] args) throws Exception {
        var ctx = new Context();
        for (String item : new String[]{"holder", "changed", "holder", "update", "foreign"}) {
            Files.copy(Path.of(item + ".apk"), Smoke.BASE, StandardCopyOption.REPLACE_EXISTING);
            var info = ctx.pm.info;
            info.signingInfo = PackageManager.getVerifiedSigningInfo("base.apk", 2);
            info.version = item.equals("update") ? 180 : 179;
            info.versionName = Long.toString(info.version);
            ctx.pm.reads = ctx.pm.archives = 0;
            if (item.equals("holder")) {
                Smoke.check("PASS".equals(Probe.test(PinnedHolder.readSnapshot(ctx))));
                Smoke.clean();
            } else {
                Smoke.reject(ctx, 1, 0);
            }
        }
    }
}
