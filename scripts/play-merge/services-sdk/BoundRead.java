// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat.review;

import android.os.IBinder;
import android.os.Looper;
import android.os.Parcel;
import android.os.RemoteException;

/**
 * One review of a previously verified binding, with no configuration publication.
 * The owner must retire this object on disconnect or package/configuration change.
 * A descriptor identifies the protocol. It says nothing about package identity.
 */
final class BoundRead implements AutoCloseable {
    // A local comparison only. No Binder transactions under the object's monitor.
    interface Current {
        boolean stillValid();
    }

    private final IBinder server;
    private final Current generation;
    private final IBinder.DeathRecipient gone = this::close;
    private boolean started;
    private boolean retired;

    BoundRead(IBinder verifiedEndpoint, Current generation) {
        this.server = java.util.Objects.requireNonNull(verifiedEndpoint);
        this.generation = java.util.Objects.requireNonNull(generation);
    }

    @Override public synchronized void close() {
        retired = true;
    }

    private synchronized void begin() {
        if (started || retired) throw new SecurityException();
        started = true;
    }

    private void validate() throws RemoteException {
        synchronized (this) {
            if (retired) throw new SecurityException();
        }
        if (!generation.stillValid() || !server.isBinderAlive()
                || !IGms2Gca.DESCRIPTOR.equals(server.getInterfaceDescriptor())) {
            throw new SecurityException();
        }
        synchronized (this) {
            if (retired) throw new SecurityException();
        }
    }

    private Caps request(int operation, String pkg, IBinder lifetime) throws RemoteException {
        Parcel data = Parcel.obtain(server);
        Parcel reply = Parcel.obtain();
        try {
            data.writeInterfaceToken(IGms2Gca.DESCRIPTOR);
            if (operation == IGms2Gca.Stub.TRANSACTION_connect) {
                data.writeString(pkg);
                data.writeString(pkg);
                data.writeStrongBinder(lifetime);
            }
            validate();
            if (!server.transact(operation, data, reply, 0)) throw new SecurityException();
            // Accept only the bare success header followed by one 64-bit value. An
            // exception parcel, auxiliary header or additional payload is a denial.
            if (reply.dataPosition() != 0 || reply.dataSize() != 12 || reply.hasFileDescriptors()
                    || reply.readInt() != 0) throw new SecurityException();
            long word = reply.readLong();
            reply.enforceNoDataAvail();
            validate();
            return Caps.decode(word);
        } finally {
            reply.recycle();
            data.recycle();
        }
    }

    Caps review(String mainProcess, IBinder lifetime) throws RemoteException {
        begin();
        boolean linked = false;
        try {
            if (Looper.myLooper() == Looper.getMainLooper()
                    || !("com.google.android.gms".equals(mainProcess)
                    || "com.android.vending".equals(mainProcess))
                    || lifetime == null || !lifetime.isBinderAlive()) throw new SecurityException();
            server.linkToDeath(gone, 0);
            linked = true;
            request(IGms2Gca.Stub.TRANSACTION_connect, mainProcess, lifetime);
            Caps caps = request(IGms2Gca.Stub.TRANSACTION_getConfig, null, null);
            if (!lifetime.isBinderAlive()) throw new SecurityException();
            validate();
            synchronized (this) {
                if (retired) throw new SecurityException();
                retired = true;
                return caps;
            }
        } finally {
            close();
            if (linked) server.unlinkToDeath(gone, 0);
        }
    }
}
