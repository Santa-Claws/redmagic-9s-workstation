package org.redmagicworkstation.bindtrial;

import android.app.Service;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Binder;
import android.os.IBinder;
import android.os.Parcel;
import android.os.Process;
import android.os.RemoteException;
import app.grapheneos.gmscompat.SdkIdentity;

/** No package names or test parameters accepted over IPC. */
public final class Probe extends Service {
    static final String CLIENT = "org.redmagicworkstation.bindtrial.client";
    static final String RECEIVER = "org.redmagicworkstation.bindtrial.receiver";
    static final String TOKEN = "org.redmagicworkstation.bindtrial.v1";
    static final int CHECK = IBinder.FIRST_CALL_TRANSACTION;
    static final int FORWARD = CHECK + 1;
    static final int ISOLATED = CHECK + 2;

    static boolean ask(IBinder peer, int code, IBinder forward) throws RemoteException {
        Parcel data = Parcel.obtain(peer);
        Parcel result = Parcel.obtain();
        try {
            data.writeInterfaceToken(TOKEN);
            if (forward != null) data.writeStrongBinder(forward);
            if (!peer.transact(code, data, result, 0)) return false;
            result.readException();
            boolean ok = result.readBoolean();
            result.enforceNoDataAvail();
            return ok;
        } finally {
            data.recycle();
            result.recycle();
        }
    }

    private static boolean denied(Runnable operation) {
        try {
            operation.run();
            return false;
        } catch (SecurityException expected) {
            return true;
        }
    }

    private boolean check(int code) {
        int uid = Binder.getCallingUidOrThrow();
        if (Binder.getCallingPid() == Process.myPid()) return false;
        if (code == ISOLATED) {
            return Process.isIsolatedUid(uid) && RECEIVER.equals(getPackageName())
                    && denied(() -> SdkIdentity.requireClient(this, CLIENT));
        }
        PackageManager pm = getPackageManager();
        try {
            if (uid != pm.getPackageUid(CLIENT, 0) ||
                    pm.checkSignatures(CLIENT, RECEIVER) != PackageManager.SIGNATURE_MATCH) {
                return false;
            }
        } catch (PackageManager.NameNotFoundException e) {
            return false;
        }
        if (CLIENT.equals(getPackageName())) {
            return uid == Process.myUid() && denied(() -> SdkIdentity.requireClient(this, CLIENT));
        }
        if (!RECEIVER.equals(getPackageName()) || uid == Process.myUid()
                || !CLIENT.equals(SdkIdentity.requireClient(this, CLIENT))
                || !CLIENT.equals(SdkIdentity.requireClient(this, null))
                || !denied(() -> SdkIdentity.requireClient(this, RECEIVER))
                || !denied(() -> SdkIdentity.requireRole(this, CLIENT))
                || !denied(() -> SdkIdentity.requireRole(this, null))) return false;
        long token = Binder.clearCallingIdentity();
        try {
            if (Binder.getCallingUid() != Process.myUid()
                    || !denied(() -> SdkIdentity.requireClient(this, null))) return false;
        } finally {
            Binder.restoreCallingIdentity(token);
        }
        return uid == Binder.getCallingUidOrThrow()
                && CLIENT.equals(SdkIdentity.requireClient(this, CLIENT));
    }

    @Override public IBinder onBind(Intent intent) {
        return new Binder() {
            @Override protected boolean onTransact(int code, Parcel data, Parcel reply, int flags)
                    throws RemoteException {
                if (code != CHECK && code != ISOLATED) return super.onTransact(code, data, reply, flags);
                if (reply == null || (flags & FLAG_ONEWAY) != 0) return false;
                data.enforceInterface(TOKEN);
                data.enforceNoDataAvail();
                boolean ok = check(code);
                reply.writeNoException();
                reply.writeBoolean(ok);
                return true;
            }
        };
    }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        stopSelfResult(id);
        return START_NOT_STICKY;
    }
}
