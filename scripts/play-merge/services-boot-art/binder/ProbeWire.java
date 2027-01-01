// SPDX-License-Identifier: Apache-2.0
package android.app;

import android.content.pm.ApplicationInfo;
import android.os.Binder;
import android.os.IBinder;
import android.os.Parcel;
import android.os.Process;
import android.os.RemoteException;

/** Only the fixed synthetic metadata crosses IPC. Observations remain process-local. */
final class ProbeWire {
    private static IBinder provider;
    private static int requests;

    static void verify(IBinder remote) {
        provider = remote;
        try {
            StartupProbe.main(new String[0]);
            // 16 initial metadata calls, 16 first replies, 13 final replies.
            Smoke.check(requests == 45);
            System.out.println("GUEST OBSERVATION OK requests=45");
        } finally {
            provider = null;
        }
    }

    static void respond(Parcel data, Parcel reply) {
        int mode = data.readInt();
        int step = data.readInt();
        data.enforceNoDataAvail();
        Smoke.check(mode >= 0 && mode < 16 && step >= 0 && step <= 2);
        int uid = Binder.getCallingUid();
        reply.writeNoException();
        if (step == 0) {
            reply.writeTypedObject(StartupProbe.app(uid, mode != 0), 0);
        } else {
            boolean second = step == 2;
            int subject = !second && mode == 4 ? uid + 1 : uid;
            long stamp = second && mode == 10 ? 32 : 30;
            reply.writeBundle(StartupProbe.reply(subject, stamp, mode, second));
        }
    }

    static Object read(int mode, int step) {
        Parcel data = Parcel.obtain();
        Parcel result = Parcel.obtain();
        try {
            data.writeInterfaceToken(Smoke.DESC);
            data.writeInt(Process.myPid());
            data.writeInt(mode);
            data.writeInt(step);
            Smoke.check(provider.transact(Smoke.METADATA, data, result, 0));
            result.readException();
            Object value = step == 0 ? result.readTypedObject(ApplicationInfo.CREATOR)
                    : result.readBundle(null);
            result.enforceNoDataAvail();
            requests++;
            return value;
        } catch (RemoteException dead) {
            throw new IllegalStateException(dead);
        } finally {
            data.recycle();
            result.recycle();
        }
    }
}
