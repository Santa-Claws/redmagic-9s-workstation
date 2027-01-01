// SPDX-License-Identifier: Apache-2.0
package app.grapheneos.gmscompat;

import android.os.IBinder;
import android.os.Parcel;

/** No active endpoint. Bound incoming data before calling a generated AIDL decoder. */
final class Request {
    private Request() {}

    static void shape(int code, Parcel data, Parcel reply, int flags, boolean main) {
        if (flags != 0 || data == null || reply == null || data.dataSize() > 4096
                || data.hasFileDescriptors() || data.dataPosition() != 0
                || (code != IBinder.FIRST_CALL_TRANSACTION
                    && !(main && code == IBinder.FIRST_CALL_TRANSACTION + 13))) {
            throw new SecurityException();
        }
    }

    static void process(String owner, String claimed, String process, IBinder lifetime) {
        // This is a request consistency check. A caller-supplied name or binder never grants a role.
        if (!("com.google.android.gms".equals(owner) || "com.android.vending".equals(owner))
                || !owner.equals(claimed) || !owner.equals(process)
                || lifetime == null || !lifetime.isBinderAlive()) {
            throw new SecurityException();
        }
    }

    static void same(String first, String current) {
        if (first == null || !first.equals(current)) throw new SecurityException();
    }
}
