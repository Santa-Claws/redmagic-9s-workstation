// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.clientpair.receiver;

import android.content.Context;
import android.os.Binder;
import android.os.Parcel;
import android.os.RemoteException;
import android.util.Log;

/** No legacy implementation. Accept only the platform descriptor query. */
final class Endpoint extends Binder {
    Endpoint(Context context, int uid) {
        attachInterface(null, "com.android.internal.gmscompat.IClientOfGmsCore2Gca");
    }

    @Override protected boolean onTransact(int code, Parcel data, Parcel reply, int flags)
            throws RemoteException {
        if (code == INTERFACE_TRANSACTION) return super.onTransact(code, data, reply, flags);
        if (code >= FIRST_CALL_TRANSACTION && code <= LAST_CALL_TRANSACTION) {
            Log.e("PAIR_ENDPOINT", "UNEXPECTED_LEGACY_METHOD");
        }
        throw RpcProvider.denied();
    }
}
