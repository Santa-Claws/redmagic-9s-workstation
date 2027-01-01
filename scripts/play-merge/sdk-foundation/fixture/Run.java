// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.startupclient;

import android.app.Activity;
import android.app.Application;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ProviderInfo;
import android.os.Binder;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Parcel;
import android.os.Process;
import android.os.RemoteException;
import android.os.UserHandle;
import android.util.Log;

import com.android.internal.gmscompat.IGca2Gms;
import com.android.internal.gmscompat.IGms2Gca;
import com.android.internal.gmscompat.Verify;

public final class Run extends Activity {
    private static final String CLIENT = "org.redmagicworkstation.startupclient";
    private static final String SERVER = "org.redmagicworkstation.holderparser";
    private static final String AUTHORITY = SERVER + ".startup";
    private static final String PERMISSION = SERVER + ".STARTUP_TRIAL";
    private static final String PREFIX = "com.android.internal.gmscompat.IGms2Gca.";
    private static final String CURRENT = PREFIX +
            "StartupV2_696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd";
    private static final String PRIOR = PREFIX +
            "StartupV1_e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244";
    private final Handler main = new Handler(Looper.getMainLooper());
    private boolean finished;

    private static final class Inert extends IGca2Gms.Stub {
        volatile boolean touched;
        @Override public void updateConfig(long v) { touched = true; }
        @Override public void invalidateConfigCaches() { touched = true; }
        @Override public boolean startActivityIfVisible(Intent i) { touched = true; return false; }
    }

    // One instance and one proxy across every replacement. There is no rediscovery.
    private IGms2Gca session;
    private final Inert unused = new Inert();
    private static final String[] STEPS = {
        "BEGIN", "CHANGED", "RESTORED", "REMOVED", "FOREIGN", "UPGRADE", "RECOVERED"
    };
    private int next;
    private boolean running;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (state != null) {
            complete("FAIL");
            return;
        }
        String action = getIntent().getAction();
        if ((CLIENT + ".BEGIN").equals(action)) {
            main.postDelayed(() -> complete("FAIL"), 60000);
            advance(action);
        } else if ((CLIENT + ".RUN").equals(action)) {
            main.postDelayed(() -> complete("FAIL"), 15000);
            running = true;
            new Thread(() -> {
                try {
                    String result = test();
                    main.post(() -> complete(result));
                } catch (RemoteException | RuntimeException | LinkageError failure) {
                    main.post(() -> complete("FAIL"));
                }
            }).start();
        } else {
            complete("FAIL");
        }
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        advance(intent.getAction());
    }

    private void advance(String action) {
        if (finished || running || next >= STEPS.length || !CLIENT.equals(getPackageName())
                || !(CLIENT + "." + STEPS[next]).equals(action)) {
            complete("FAIL");
            return;
        }
        int step = next++;
        running = true;
        new Thread(() -> {
            try {
                if (step == 0) session = IGms2Gca.Stub.asInterface(endpoint());
                check(session.asBinder().isBinderAlive());
                String result;
                try {
                    long value = session.connect(CLIENT, CLIENT, unused);
                    check((step == 0 || step == 2 || step == 6) && Verify.measurement(value));
                    result = "VERIFIED";
                } catch (SecurityException e) {
                    if (step == 3) {
                        check("TRIAL_MISSING".equals(e.getMessage()));
                        result = "MISSING";
                    } else {
                        check((step == 1 || step == 4 || step == 5)
                                && "No authenticated installed configuration".equals(e.getMessage()));
                        result = "REJECTED";
                    }
                }
                check(!unused.touched);
                String status = STEPS[step] + "_" + result;
                main.post(() -> {
                    if (finished) return;
                    running = false;
                    if (next == STEPS.length) complete(status);
                    else Log.i("STARTUP_TRIAL", status);
                });
            } catch (RemoteException | RuntimeException | LinkageError failure) {
                main.post(() -> complete("FAIL"));
            }
        }).start();
    }

    private void complete(String result) {
        if (finished) return;
        finished = true;
        main.removeCallbacksAndMessages(null);
        Log.i("STARTUP_TRIAL", result);
        finish();
    }

    @Override protected void onDestroy() {
        if (!finished) complete("FAIL");
        super.onDestroy();
    }

    private static void check(boolean ok) {
        if (!ok) throw new IllegalStateException();
    }

    private IBinder endpoint() throws RemoteException {
        PackageManager pm = getPackageManager();
        ProviderInfo p = pm.resolveContentProvider(AUTHORITY, 0);
        check(p != null && AUTHORITY.equals(p.authority) && SERVER.equals(p.packageName)
                && (SERVER + ".StartupProvider").equals(p.name)
                && p.enabled && p.exported && !p.grantUriPermissions
                && PERMISSION.equals(p.readPermission) && PERMISSION.equals(p.writePermission)
                && p.applicationInfo.uid != Process.myUid() && Process.isApplicationUid(p.applicationInfo.uid)
                && Process.myUserHandle().equals(UserHandle.getUserHandleForUid(p.applicationInfo.uid))
                && pm.checkSignatures(SERVER, getPackageName()) == PackageManager.SIGNATURE_MATCH);
        Bundle b = getContentResolver().call(AUTHORITY, "startup", null, null);
        check(b != null && b.size() == 1 && !b.hasFileDescriptors());
        IBinder remote = b.getBinder("endpoint");
        check(remote != null && !(remote instanceof Binder) && remote.isBinderAlive()
                && remote.pingBinder() && CURRENT.equals(remote.getInterfaceDescriptor())
                && remote.queryLocalInterface(CURRENT) == null);
        return remote;
    }

    private interface Probe { void run() throws RemoteException; }

    private static void denied(Probe probe) throws RemoteException {
        try {
            probe.run();
        } catch (SecurityException e) {
            check("TRIAL_DENIED".equals(e.getMessage()));
            return;
        }
        throw new IllegalStateException();
    }

    private static void stale(IBinder remote, Inert callback) throws RemoteException {
        Parcel data = Parcel.obtain(), reply = Parcel.obtain();
        try {
            data.writeInterfaceToken(PRIOR);
            data.writeString(CLIENT);
            data.writeString(CLIENT);
            data.writeStrongBinder(callback);
            check(remote.transact(IBinder.FIRST_CALL_TRANSACTION + 1, data, reply, 0));
            try {
                reply.readException();
            } catch (SecurityException expected) {
                check("Binder invocation to an incorrect interface".equals(expected.getMessage()));
                return;
            }
            throw new IllegalStateException();
        } finally {
            reply.recycle();
            data.recycle();
        }
    }

    private String test() throws RemoteException {
        String own = getPackageName();
        boolean wrong = (CLIENT + ".wrong").equals(own);
        check((CLIENT.equals(own) || wrong) && own.equals(Application.getProcessName())
                && Build.VERSION.SDK_INT == 36 && Process.isApplicationUid(Process.myUid())
                && Process.myUserHandle().equals(UserHandle.getUserHandleForUid(0)));
        IBinder remote = endpoint();
        IGms2Gca api = IGms2Gca.Stub.asInterface(remote);
        Inert callback = new Inert();
        if (wrong) {
            denied(() -> api.connect(CLIENT, CLIENT, callback));
            denied(() -> api.connect(own, own, callback));
            check(!callback.touched);
            return "DENIED";
        }
        denied(() -> api.connect(null, CLIENT, callback));
        denied(() -> api.connect(SERVER, CLIENT, callback));
        denied(() -> api.connect(CLIENT, null, callback));
        denied(() -> api.connect(CLIENT, CLIENT + ":other", callback));
        denied(() -> api.connect(CLIENT, CLIENT, null));
        denied(() -> api.requestConfigUpdate("trial"));
        denied(() -> api.connectGmsCore(CLIENT, callback, null));
        stale(remote, callback);
        long token;
        try {
            token = api.connect(CLIENT, CLIENT, callback);
        } catch (SecurityException e) {
            check(!callback.touched && "TRIAL_MISSING".equals(e.getMessage()));
            return "MISSING";
        }
        check(!callback.touched && Verify.measurement(token));
        return "PASS";
    }
}
