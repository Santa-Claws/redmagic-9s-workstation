package org.redmagicworkstation.protocoltrial;

import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Binder;
import android.os.Bundle;
import android.os.IBinder;
import android.os.Parcel;
import android.os.Process;
import android.os.RemoteException;
import app.grapheneos.gmscompat.wire.IClientOfGmsCore2Gca;

public final class Relay extends Service {
    static final String BASE = "org.redmagicworkstation.protocoltrial";
    static final String CLIENT = BASE + ".client";
    static final String THIRD = BASE + ".relay";
    static final String RECEIVER = BASE + ".receiver";
    private static final String AUTH = RECEIVER + ".RpcProvider";
    private static final String TOKEN = BASE + ".Forward";
    private static final int FORWARD = IBinder.FIRST_CALL_TRANSACTION;

    static boolean peers(Context ctx) throws PackageManager.NameNotFoundException {
        PackageManager pm = ctx.getPackageManager();
        int c = pm.getPackageUid(CLIENT, 0);
        int r = pm.getPackageUid(RECEIVER, 0);
        int t = pm.getPackageUid(THIRD, 0);
        return CLIENT.equals(ctx.getPackageName()) && c == Process.myUid() && c != t && r != t && r != c
                && pm.checkSignatures(CLIENT, RECEIVER) == PackageManager.SIGNATURE_MATCH
                && pm.checkSignatures(CLIENT, THIRD) == PackageManager.SIGNATURE_MATCH;
    }

    private static boolean remote(IBinder target) throws RemoteException {
        return target != null && !(target instanceof Binder) && target.pingBinder()
                && IClientOfGmsCore2Gca.DESCRIPTOR.equals(target.getInterfaceDescriptor());
    }

    static String exercise(Context ctx, IBinder[] peers) throws RemoteException {
        Bundle bundle = ctx.getContentResolver().call(AUTH, "1", null, null);
        IBinder target = bundle == null ? null : bundle.getBinder("binder");
        if (!remote(target)) return "FAIL_ACQUIRE";
        IClientOfGmsCore2Gca api = IClientOfGmsCore2Gca.Stub.asInterface(target);
        for (int i = 0; i < 2; i++) {
            if (api.noteBinderUse(CLIENT, 17, "trial.before") != 0) return "FAIL_BEFORE";
            Parcel request = Parcel.obtain(peers[i]), reply = Parcel.obtain();
            try {
                request.writeInterfaceToken(TOKEN);
                request.writeStrongBinder(target);
                if (!peers[i].transact(FORWARD, request, reply, 0)) return "FAIL_FORWARD";
                reply.readException();
                if (reply.readBoolean() != (i == 1)) return "FAIL_PROCESS";
                String result = reply.readString();
                reply.enforceNoDataAvail();
                if (!"OK".equals(result)) return (i == 0 ? "FAIL_THIRD_" : "FAIL_ISOLATED_") + result;
            } finally {
                reply.recycle();
                request.recycle();
            }
            if (api.noteBinderUse(CLIENT, 17, "trial.after") != 0) return "FAIL_AFTER";
        }
        return "PASS";
    }

    private String challenge(IBinder target, boolean isolated) throws RemoteException {
        if (!remote(target)) return "HANDLE";
        // Acquisition also gives the provider visibility of the ordinary calling package.
        try {
            getContentResolver().call(AUTH, "1", null, null);
            return "DIRECT";
        } catch (SecurityException denied) {
            if (!isolated && !"RPC_PAIR".equals(denied.getMessage())) return "VISIBILITY";
        }
        IClientOfGmsCore2Gca api = IClientOfGmsCore2Gca.Stub.asInterface(target);
        try {
            api.noteBinderUse(THIRD, 17, "trial.own");
            return "USE";
        } catch (SecurityException denied) {
            if (!isolated && !"RPC_PAIR".equals(denied.getMessage())) return "PAIR";
        }
        try {
            api.noteBinderUse(CLIENT, 17, "trial.spoof");
            return "SPOOF";
        } catch (SecurityException denied) {
            if ("RPC_PAIR".equals(denied.getMessage())) return "IDENTITY";
        }
        try {
            api.getGmsCoreFileProxyService();
            return "FILE";
        } catch (SecurityException denied) {
            if (!isolated && !"RPC_PAIR".equals(denied.getMessage())) return "FILE_PAIR";
        }
        return "OK";
    }

    @Override public IBinder onBind(Intent intent) {
        return new Binder() {
            @Override protected boolean onTransact(int code, Parcel data, Parcel reply, int flags)
                    throws RemoteException {
                if (code != FORWARD) return super.onTransact(code, data, reply, flags);
                if (reply == null || (flags & FLAG_ONEWAY) != 0) return false;
                data.enforceInterface(TOKEN);
                boolean isolated = Process.isIsolated();
                if (isolated) {
                    // Only the client declares this private, isolated service.
                    if (!CLIENT.equals(getPackageName())) throw new SecurityException();
                } else {
                    PackageManager pm = getPackageManager();
                    int uid = Binder.getCallingUidOrThrow();
                    if (!THIRD.equals(getPackageName()) || uid == Process.myUid()
                            || !CLIENT.equals(pm.getNameForUid(uid))
                            || pm.checkSignatures(CLIENT, THIRD) != PackageManager.SIGNATURE_MATCH) {
                        throw new SecurityException();
                    }
                }
                IBinder target = data.readStrongBinder();
                data.enforceNoDataAvail();
                String outcome = challenge(target, isolated);
                reply.writeNoException();
                reply.writeBoolean(isolated);
                reply.writeString(outcome);
                return true;
            }
        };
    }
}
