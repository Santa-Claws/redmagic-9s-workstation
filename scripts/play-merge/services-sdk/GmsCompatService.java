// SPDX-License-Identifier: Apache-2.0
package app.grapheneos.gmscompat;

import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.os.IBinder;
import android.os.Parcel;
import android.os.RemoteException;

import app.grapheneos.gmscompat.wire.IGms2Gca;

/** Disabled, unexported service. Only the two reviewed calls have wire representations. */
public final class GmsCompatService extends Service {
    @Override public IBinder onBind(Intent intent) {
        return new Receiver(getApplicationContext());
    }

    static final class Receiver extends IGms2Gca.Stub {
        private final Context owner;

        Receiver(Context owner) {
            this.owner = owner;
        }

        @Override public boolean onTransact(int code, Parcel in, Parcel out, int flags)
                throws RemoteException {
            if (code == INTERFACE_TRANSACTION) return super.onTransact(code, in, out, flags);
            Request.shape(code, in, out, flags, true);
            SdkIdentity.requireRole(owner, null);
            if (code == FIRST_CALL_TRANSACTION + 13) {
                // The SDK 36 generator omits enforceNoDataAvail for zero arguments.
                in.enforceInterface(DESCRIPTOR);
                in.enforceNoDataAvail();
                long value = getConfig();
                out.writeNoException();
                out.writeLong(value);
                return true;
            }
            return super.onTransact(code, in, out, flags);
        }

        private long verified(String expected) {
            long value = Snapshot.read(owner);
            Request.same(expected, SdkIdentity.requireRole(owner, expected));
            return value;
        }

        @Override public long connect(String pkg, String process, IBinder lifetime) {
            String caller = SdkIdentity.requireRole(owner, pkg);
            Request.process(caller, pkg, process, lifetime);
            return verified(caller);
        }

        @Override public long getConfig() {
            return verified(SdkIdentity.requireRole(owner, null));
        }
    }
}
