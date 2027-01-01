// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holderparser;

import android.content.Context;
import android.content.pm.PackageManager;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

final class Test {
    final Context ctx = new Context();
    final Live session;

    Test(long millis) { session = new Live(millis); }

    void install(String name, boolean updateMetadata) throws Exception {
        Files.copy(Path.of(name + ".apk"), Smoke.BASE, StandardCopyOption.REPLACE_EXISTING);
        ctx.pm.info.signingInfo = PackageManager.getVerifiedSigningInfo("base.apk", 2);
        if (updateMetadata) ctx.pm.info.lastUpdateTime++;
    }

    void send(String action, String expected) throws Exception {
        session.signal(ctx, action);
        await(expected);
    }

    void await(String expected) throws Exception {
        for (int n = 0; n < 2000; n++) {
            if (session.status().equals(expected)) return;
            Thread.sleep(2);
        }
        throw new AssertionError("Expected " + expected + ", observed " + session.status());
    }

    void setup() throws Exception {
        install("holder", true);
        send("BEGIN", "AUTHORIZED");
        install("changed", true);
        send("CHANGED", "REJECTED");
        install("holder", true);
        send("RESTORE", "RESTORED");
        send("CONTROL", "HOLD_CONTROL");
        Smoke.clean();
        send("RELEASE", "CONTROL_PASS");
        send("RACE", "HOLD_RACE");
        Smoke.clean();
    }

    public static void main(String[] args) throws Exception {
        var ok = new Test(3000);
        ok.setup();
        ok.install("changed", true);
        ok.send("RELEASE", "RACE_DENIED");
        ok.send("CHECK", "CONFIRMED");
        ok.install("holder", true);
        ok.send("RECOVER", "PASS");

        var stale = new Test(3000);
        stale.setup();
        stale.install("changed", false);
        stale.send("RELEASE", "STALE_ACCEPT");
        new Test(3000).send("RELEASE", "RESTART_OR_ORDER");

        var late = new Test(350);
        late.setup();
        late.await("TIMEOUT");

        var wrong = new Test(3000);
        wrong.install("holder", true);
        wrong.send("BEGIN", "AUTHORIZED");
        wrong.send("CHANGED", "UNEXPECTED_ACCEPT");

        var missing = new Test(3000);
        missing.install("holder", true);
        missing.send("BEGIN", "AUTHORIZED");
        missing.ctx.pm.info = null;
        missing.send("CHANGED", "EARLY_FAILURE");
        Smoke.clean();
    }
}
