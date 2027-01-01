// SPDX-License-Identifier: Apache-2.0
package app.grapheneos.gmscompat;

import android.os.IBinder;
import android.os.Parcel;

/** No active endpoint. Bound incoming data before calling a generated AIDL decoder. */
final class Request {
    private Request() {}

    // Android 16 native Binder adds TF_ACCEPT_FDS on send. BinderProxy can also
    // request noted AppOps. These are transport flags, never permission checks.
    private static final int ACCEPT_FDS = 0x10;
    private static final int COLLECT_NOTED_OPS = 0x02;

    static void shape(int code, Parcel data, Parcel reply, int flags, boolean main) {
        if ((flags != 0 && flags != ACCEPT_FDS && flags != (ACCEPT_FDS | COLLECT_NOTED_OPS))
                || data == null || reply == null || data.dataSize() > 4096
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
