package org.redmagicworkstation.fixture;

import android.content.Context;
import android.content.pm.PackageManager;
import android.os.Binder;
import android.os.Process;
import android.os.RemoteException;

final class Peers {
    static final String PREFIX = "org.redmagicworkstation.fixture";
    static final String RUNNER = PREFIX + ".runner";
    static final String GATE = PREFIX + ".gate";
    static final String RELAY = PREFIX + ".relay";

    static int peer(Context ctx, String pkg) {
        PackageManager pm = ctx.getPackageManager();
        try {
            int uid = pm.getApplicationInfo(pkg, 0).uid;
            if (uid != Process.myUid() &&
                    pm.checkSignatures(ctx.getPackageName(), pkg) == PackageManager.SIGNATURE_MATCH) {
                return uid;
            }
        } catch (PackageManager.NameNotFoundException ignored) {}
        throw new IllegalStateException("missing or invalid fixture peer");
    }

    static void requireRunner(Context ctx) {
        if (Binder.getCallingUid() != peer(ctx, RUNNER)) throw new SecurityException();
    }

    interface Operation {
        void run() throws RemoteException;
    }

    static void denied(Operation operation) throws RemoteException {
        try {
            operation.run();
        } catch (SecurityException expected) {
            return;
        }
        throw new IllegalStateException("call unexpectedly accepted");
    }
}
