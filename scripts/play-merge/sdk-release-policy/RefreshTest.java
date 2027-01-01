// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holderparser;

import android.content.Context;
import android.content.pm.PackageManager;
import java.nio.file.Files;
import java.nio.file.Path;
import org.redmagicworkstation.holderparser.Release.GmsCompatConfig;
import static org.redmagicworkstation.holderparser.Release.*;

final class RefreshTest {
    static StoreLimits limits(GmsCompatConfig c) {
        return c == null ? null : new StoreLimits(c.version, c.maxGmsCoreVersion, c.maxPlayStoreVersion);
    }

    static void attempt(Context owner, String name, GmsCompatConfig local, GmsCompatConfig remote,
                        long expected, boolean read) {
        var params = new PackageInstaller.SessionParams();
        params.appPackageName = name;
        GmsHooks.config = local;
        GmsCompatApp.calls = 0;
        GmsCompatApp.reply = remote;
        int before = owner.pm.reads;
        GmsCompatApp.filter = reply -> {
            StoreLimits verified = StoreLimits.recheck(owner, limits(GmsHooks.config()), limits(reply));
            return new GmsCompatConfig(verified.version(), verified.core(), verified.store());
        };
        try {
            adjustSessionParams(params);
            check(expected > 0 && params.maxAllowedVersion == expected);
        } catch (SecurityException denied) {
            check(expected == 0 && params.maxAllowedVersion == Long.MAX_VALUE);
        }
        check(GmsCompatApp.calls == 1 && GmsHooks.config == local && (owner.pm.reads > before) == read);
    }

    public static void main(String[] args) throws Exception {
        Files.createDirectory(Path.of("cache"));
        Files.copy(Path.of("holder.apk"), Smoke.BASE);
        Smoke.signer = PackageManager.getVerifiedSigningInfo("base.apk", 2).certs[0].toByteArray();
        var owner = Smoke.fresh();
        long core = Long.parseLong(args[0]), store = Long.parseLong(args[1]);
        var right = new GmsCompatConfig(179, core, store);
        for (String name : new String[]{GmsInfo.PACKAGE_GMS_CORE, GmsInfo.PACKAGE_PLAY_STORE}) {
            long cap = name.equals(GmsInfo.PACKAGE_GMS_CORE) ? core : store;
            attempt(owner, name, right, new GmsCompatConfig(179, core, store), cap, true);
            attempt(owner, name, null, right, 0, false);
            attempt(owner, name, right, null, 0, false);
            for (var wrong : new GmsCompatConfig[]{
                    new GmsCompatConfig(170, core, store), new GmsCompatConfig(178, 11, 12),
                    new GmsCompatConfig(180, core, store), new GmsCompatConfig((1L << 32) + 179, core, store),
                    new GmsCompatConfig(179, core - 1, store), new GmsCompatConfig(179, core, Long.MAX_VALUE)}) {
                attempt(owner, name, right, wrong, 0, false);
                attempt(owner, name, wrong, right, 0, false);
                attempt(owner, name, wrong, wrong, 0, true);
            }
            // Same two limit copies after removal, replacement during selection or payload mutation.
            var missing = Smoke.fresh();
            missing.pm.info = null;
            attempt(missing, name, right, right, 0, true);
            var changed = Smoke.fresh();
            changed.pm.change = p -> p.lastUpdateTime++;
            attempt(changed, name, right, right, 0, true);
            byte[] original = Files.readAllBytes(Smoke.BASE);
            byte[] altered = original.clone();
            altered[altered.length / 2] ^= 1;
            Files.write(Smoke.BASE, altered);
            attempt(owner, name, right, right, 0, true);
            Files.write(Smoke.BASE, original);
            Smoke.clean();
        }
        System.out.println("PASS " + checks + " Store limit recheck assertions.");
    }
}
