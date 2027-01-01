// SPDX-License-Identifier: Apache-2.0
package android.os;

import java.util.concurrent.CountDownLatch;

/** Disposable Binder context on a fresh binderfs. No services, handles, or registration. */
public final class Empty extends Binder {
    static final int DONE = IBinder.FIRST_CALL_TRANSACTION + 999;
    public final CountDownLatch done = new CountDownLatch(1);
    private boolean activity, compat;

    @Override protected synchronized boolean onTransact(int code, Parcel data, Parcel reply, int flags) {
        if (getCallingUid() != 10001 || (flags & IBinder.FLAG_ONEWAY) != 0) return false;
        if (code == DONE) {
            data.enforceNoDataAvail();
            if (!activity || !compat) throw new AssertionError("missing fallback");
            reply.writeNoException();
            done.countDown();
            return true;
        }
        if (code != IServiceManager.Stub.TRANSACTION_checkService2
                && code != IServiceManager.Stub.TRANSACTION_getService2) return false;
        data.enforceInterface(IServiceManager.DESCRIPTOR);
        String requested = data.readString();
        data.enforceNoDataAvail();
        if ("activity".equals(requested)) activity = true;
        else if ("platform_compat".equals(requested)) compat = true;
        else return false;
        reply.writeNoException();
        reply.writeTypedObject(Service.serviceWithMetadata(new ServiceWithMetadata()), 0);
        System.out.println("EMPTY NULL");
        return true;
    }

    public static void finish(IBinder context) throws RemoteException {
        Parcel data = Parcel.obtain(), reply = Parcel.obtain();
        try {
            if (!context.transact(DONE, data, reply, 0)) throw new AssertionError("missing endpoint");
            reply.readException();
        } finally {
            data.recycle();
            reply.recycle();
        }
    }
}
