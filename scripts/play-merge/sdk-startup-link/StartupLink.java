// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.startupclient;

import android.app.Application;
import android.content.ContentProviderClient;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ProviderInfo;
import android.os.Binder;
import android.os.Build;
import android.os.Bundle;
import android.os.IBinder;
import android.os.Looper;
import android.os.Parcel;
import android.os.Process;
import android.os.RemoteException;
import android.os.UserHandle;

import com.android.internal.gmscompat.IGca2Gms;
import com.android.internal.gmscompat.IGms2Gca;
import com.android.internal.gmscompat.Verify;

/** Disposable independent-signer fixture only. No global handle or decoded state. */
final class StartupLink {
    private StartupLink() {}
    private static final String CLIENT = "org.redmagicworkstation.startupclient";
    private static final String SERVER = "org.redmagicworkstation.holderparser";
    private static final String AUTHORITY = SERVER + ".startup";

    static boolean measure(Context context) {
        if (false) return trial(context);
        return false;
    }

    // Explicit test call only, from a dedicated worker in the disposable SDK client.
    static boolean trial(Context context) {
        try {
            if (!Peer.INDEPENDENT || Build.VERSION.SDK_INT != 36 || context == null
                    || Looper.myLooper() != null || !CLIENT.equals(context.getPackageName())
                    || !CLIENT.equals(Application.getProcessName())
                    || !Process.myUserHandle().equals(UserHandle.getUserHandleForUid(0))) return false;
            int uid = Process.myUid();
            if (uid < Process.FIRST_APPLICATION_UID || uid > Process.LAST_APPLICATION_UID
                    || context.getApplicationInfo().uid != uid) return false;
            return new AndroidAttempt(context).perform();
        } catch (RuntimeException | LinkageError unavailable) {
            return false;
        }
    }

    static boolean matches(ProviderInfo p) {
        return p != null && AUTHORITY.equals(p.authority) && SERVER.equals(p.packageName)
                && (SERVER + ".StartupProvider").equals(p.name) && SERVER.equals(p.processName)
                && p.enabled && p.exported && !p.grantUriPermissions && !p.multiprocess
                && p.readPermission == null && p.writePermission == null
                && p.applicationInfo != null && SERVER.equals(p.applicationInfo.packageName)
                && SERVER.equals(p.applicationInfo.processName) && p.applicationInfo.enabled;
    }

    // The host drives this exact sequence with a scripted provider lifecycle.
    abstract static class Attempt implements AutoCloseable {
        abstract int authenticatedUid();
        abstract boolean acquire();
        abstract boolean discover() throws RemoteException;
        abstract long connect() throws RemoteException;
        abstract boolean intact();
        @Override public abstract void close();

        final boolean perform() {
            try (Attempt scope = this) {
                int uid = authenticatedUid();
                if (uid < Process.FIRST_APPLICATION_UID || uid > Process.LAST_APPLICATION_UID
                        || !acquire() || authenticatedUid() != uid || !discover()
                        || authenticatedUid() != uid) return false;
                long token = connect();
                return authenticatedUid() == uid && intact() && Verify.measurement(token);
            } catch (RemoteException | RuntimeException | LinkageError unavailable) {
                return false;
            }
        }
    }

    private static final class AndroidAttempt extends Attempt {
        private final Context context;
        private final Inert callback = new Inert();
        private ContentProviderClient provider;
        private IBinder remote;

        AndroidAttempt(Context context) { this.context = context; }

        @Override int authenticatedUid() {
            ProviderInfo p = context.getPackageManager().resolveContentProvider(AUTHORITY, 0);
            if (!matches(p)) throw new SecurityException();
            int uid = p.applicationInfo.uid;
            Peer.require(context, uid, SERVER);
            return uid;
        }

        @Override boolean acquire() {
            provider = context.getContentResolver().acquireUnstableContentProviderClient(AUTHORITY);
            return provider != null;
        }

        @Override boolean discover() throws RemoteException {
            Bundle reply = provider.call("startup", null, null);
            if (reply == null || reply.size() != 1 || reply.hasFileDescriptors()) return false;
            remote = reply.getBinder("endpoint");
            return remote != null && !(remote instanceof Binder) && remote.isBinderAlive()
                    && remote.pingBinder() && IGms2Gca.DESCRIPTOR.equals(remote.getInterfaceDescriptor())
                    && remote.queryLocalInterface(IGms2Gca.DESCRIPTOR) == null;
        }

        @Override long connect() throws RemoteException {
            return IGms2Gca.Stub.asInterface(remote).connect(CLIENT, CLIENT, callback);
        }

        @Override boolean intact() { return remote.isBinderAlive() && !callback.touched; }

        @Override public void close() {
            if (provider != null) provider.close();
        }
    }

    private static final class Inert extends IGca2Gms.Stub {
        volatile boolean touched;
        @Override public boolean onTransact(int code, Parcel in, Parcel out, int flags)
                throws RemoteException {
            if (code >= IBinder.FIRST_CALL_TRANSACTION && code <= IBinder.LAST_CALL_TRANSACTION) {
                touched = true;
                return false; // Never unmarshal an application transaction.
            }
            return super.onTransact(code, in, out, flags);
        }
        @Override public void updateConfig(long value) { touched = true; }
        @Override public void invalidateConfigCaches() { touched = true; }
        @Override public boolean startActivityIfVisible(Intent intent) { touched = true; return false; }
    }
}
