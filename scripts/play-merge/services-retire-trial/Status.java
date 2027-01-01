// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.retiretrial.receiver;

import android.app.Application;
import android.app.Service;
import android.content.*;
import android.content.pm.PackageManager;
import android.os.*;
import android.util.Log;

/** An independent binding keeps the process alive across Start's destruction.
 * Only the two lifecycle counters can be read. Only Start's main thread writes.
 */
public final class Status extends Service {
    private static volatile int state;

    static void unbound() {
        state++;
        Log.i("RETIRE_PEER", "RETIRED");
    }

    static void destroyed() {
        state += 1 << 16;
        Log.i("RETIRE_PEER", "DESTROYED");
    }

    @Override public IBinder onBind(Intent intent) {
        if (!"STATUS".equals(intent.getAction())) return null;
        return new Binder() {
            @Override public boolean onTransact(int code, Parcel in, Parcel out, int flags) {
                Request.shape(code, in, out, flags, false);
                SdkIdentity.requireRole(getApplicationContext(), null);
                in.enforceInterface(Status.class.getName());
                in.enforceNoDataAvail();
                out.writeNoException();
                out.writeInt(state);
                return true;
            }
        };
    }
}

// Substitute the synthetic peer and sample only. Both services check the same client.
final class SdkIdentity {
    private static final String CLIENT = "org.redmagicworkstation.retiretrial.client";
    private static final String SERVER = "org.redmagicworkstation.retiretrial.receiver";

    static String requireRole(Context context, String expected) {
        if (!SERVER.equals(Application.getProcessName()) || !SERVER.equals(context.getPackageName())
                || Binder.getCallingPid() <= 0 || (expected != null && !CLIENT.equals(expected))
                || context.checkCallingPermission(SERVER + ".READ_TRIAL") != PackageManager.PERMISSION_GRANTED)
            throw new SecurityException();
        Peer.require(context, Binder.getCallingUidOrThrow(), CLIENT);
        return CLIENT;
    }
}

final class Snapshot {
    static long read(Context context) {
        if (context == null) throw new SecurityException();
        return 0x696e7fd320000021L;
    }
}
