// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.clientpair.client;

import android.app.Activity;
import android.app.Application;
import android.content.ContentProviderClient;
import android.content.pm.ProviderInfo;
import android.os.Binder;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Process;
import android.os.RemoteException;
import android.util.Log;
import com.android.internal.gmscompat.IClientOfGmsCore2Gca;

public final class Run extends Activity {
    private static final String SELF = "org.redmagicworkstation.clientpair.client";
    private static final String SERVER = "org.redmagicworkstation.clientpair.receiver";
    private static final String AUTHORITY = SERVER + ".RpcProvider";
    private static final String LEGACY = "com.android.internal.gmscompat.IClientOfGmsCore2Gca";
    private final Handler main = new Handler(Looper.getMainLooper());
    private boolean finished;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (saved != null || !SELF.equals(getPackageName()) || !SELF.equals(Application.getProcessName())
                || Build.VERSION.SDK_INT != 36 || Process.myUid() < Process.FIRST_APPLICATION_UID
                || Process.myUid() > Process.LAST_APPLICATION_UID) {
            finishTrial("FAIL");
            return;
        }
        main.postDelayed(() -> finishTrial("FAIL"), 15000);
        new Thread(() -> {
            try {
                String status = test();
                main.post(() -> finishTrial(status));
            } catch (RuntimeException | RemoteException | LinkageError e) {
                main.post(() -> finishTrial("FAIL"));
            }
        }).start();
    }

    private void finishTrial(String status) {
        if (finished) return;
        finished = true;
        main.removeCallbacksAndMessages(null);
        Log.i("CLIENT_PAIR", status);
        finish();
    }

    @Override protected void onDestroy() {
        if (!finished) finishTrial("FAIL");
        super.onDestroy();
    }

    private static void check(boolean ok) {
        if (!ok) throw new IllegalStateException();
    }

    private int receiver() {
        ProviderInfo p = getPackageManager().resolveContentProvider(AUTHORITY, 0);
        if (p == null) return -1;
        check(SERVER.equals(p.packageName) && AUTHORITY.equals(p.authority) && AUTHORITY.equals(p.name)
                && p.enabled && p.exported && !p.grantUriPermissions && !p.multiprocess
                && p.readPermission == null && p.writePermission == null
                && SERVER.equals(p.processName) && p.applicationInfo != null);
        int uid = p.applicationInfo.uid;
        Peer.require(this, uid, SERVER);
        return uid;
    }

    private String test() throws RemoteException {
        int uid;
        try {
            uid = receiver();
        } catch (SecurityException e) {
            if ("TRIAL_SIGNER".equals(e.getMessage())) return "RECEIVER_REFUSED";
            throw e;
        }
        if (uid < 0) return "UNRESOLVED";
        try (ContentProviderClient c = getContentResolver().acquireUnstableContentProviderClient(AUTHORITY)) {
            check(c != null && receiver() == uid);
            final Bundle result;
            try {
                result = c.call("1", null, null);
            } catch (SecurityException e) {
                check(receiver() == uid && "TRIAL_SIGNER".equals(e.getMessage()));
                return "CLIENT_REFUSED";
            }
            check(receiver() == uid && result != null && result.size() == 1 && !result.hasFileDescriptors());
            IBinder handle = result.getBinder("binder");
            check(handle != null && !(handle instanceof Binder) && handle.isBinderAlive() && handle.pingBinder());
            String descriptor = handle.getInterfaceDescriptor();
            check(receiver() == uid && handle.isBinderAlive());
            if (LEGACY.equals(descriptor)) return "LEGACY_REFUSED";
            check(IClientOfGmsCore2Gca.DESCRIPTOR.equals(descriptor) && handle.queryLocalInterface(descriptor) == null);
            var client = IClientOfGmsCore2Gca.Stub.asInterface(handle);
            check(client != null && client.asBinder() == handle && receiver() == uid);
            check(client.noteBinderUse(SELF, 17, "trial.unknown") == 0);
            check(handle.isBinderAlive() && receiver() == uid);
            return "MATCHED_ZERO";
        }
    }
}
