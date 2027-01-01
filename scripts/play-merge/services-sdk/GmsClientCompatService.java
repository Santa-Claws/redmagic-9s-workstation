// SPDX-License-Identifier: Apache-2.0
package app.grapheneos.gmscompat;

import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.os.IBinder;
import android.os.Parcel;
import android.os.RemoteException;

import app.grapheneos.gmscompat.wire.IClientOfGmsCore2Gca;

/** Deliberately refuse client redirection. No Binder definitions, notifications or app state. */
public final class GmsClientCompatService extends Service {
    @Override public IBinder onBind(Intent intent) {
        return new Receiver(getApplicationContext());
    }

    static final class Receiver extends IClientOfGmsCore2Gca.Stub {
        private final Context owner;

        Receiver(Context owner) {
            this.owner = owner;
        }

        @Override public boolean onTransact(int code, Parcel in, Parcel out, int flags)
                throws RemoteException {
            if (code == INTERFACE_TRANSACTION) return super.onTransact(code, in, out, flags);
            Request.shape(code, in, out, flags, false);
            SdkIdentity.requireClient(owner, null);
            return super.onTransact(code, in, out, flags);
        }

        @Override public int noteBinderUse(String claimed, int state, String name) {
            SdkIdentity.requireClient(owner, claimed);
            throw new SecurityException();
        }
    }
}
