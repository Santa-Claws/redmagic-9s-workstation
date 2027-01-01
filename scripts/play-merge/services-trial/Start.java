// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.servicepair.receiver;

import android.app.Application;
import android.app.Service;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Binder;
import android.os.IBinder;
import android.util.Log;
import org.redmagicworkstation.servicepair.wire.IStart;

public final class Start extends Service {
    static final String CLIENT = "org.redmagicworkstation.servicepair.client";
    static final String SERVER = "org.redmagicworkstation.servicepair.receiver";
    private static final String RIGHT = SERVER + ".START_TRIAL";

    static void caller(Service context, String pkg) {
        if (!SERVER.equals(Application.getProcessName()) || !SERVER.equals(context.getPackageName())
                || !CLIENT.equals(pkg) || Binder.getCallingPid() <= 0) {
            throw new SecurityException("TRIAL_CLAIM");
        }
        Peer.require(context, Binder.getCallingUid(), CLIENT);
    }

    @Override public IBinder onBind(Intent unused) {
        return new IStart.Stub() {
            @Override public int connect(String pkg, String process, IBinder token) {
                caller(Start.this, pkg);
                if (checkCallingPermission(RIGHT) != PackageManager.PERMISSION_GRANTED
                        || !CLIENT.equals(process) || token == null || !token.isBinderAlive()) {
                    throw new SecurityException("TRIAL_START");
                }
                // These arguments are claims, never the authority for a permission decision.
                Log.i("SERVICE_PEER", "START_ACCEPTED");
                return 41;
            }
        };
    }
}
