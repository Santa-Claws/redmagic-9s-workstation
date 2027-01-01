// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.replytrial.client;

import android.app.Activity;
import android.app.Application;
import android.content.*;
import android.content.pm.*;
import android.os.*;
import android.util.Log;

public final class Run extends Activity implements ServiceConnection {
    private static final String CLIENT = "org.redmagicworkstation.replytrial.client";
    private static final String SERVER = "org.redmagicworkstation.replytrial.receiver";
    private static final String RIGHT = SERVER + ".READ_TRIAL";
    private static final ComponentName TARGET = new ComponentName(SERVER, SERVER + ".Start");
    private final Handler main = new Handler(Looper.getMainLooper());
    private volatile boolean current;
    private boolean bound;
    private boolean finished;
    private int uid;
    private String mode;

    private int peer() {
        ServiceInfo info;
        try {
            info = getPackageManager().getServiceInfo(TARGET, 0);
        } catch (PackageManager.NameNotFoundException e) {
            throw new SecurityException();
        }
        if (!info.enabled || !info.exported || !RIGHT.equals(info.permission)
                || !SERVER.equals(info.packageName) || !SERVER.equals(info.processName)
                || !TARGET.getClassName().equals(info.name)
                || info.applicationInfo == null
                || (info.applicationInfo.flags & ApplicationInfo.FLAG_STOPPED) != 0
                || checkSelfPermission(RIGHT) != PackageManager.PERMISSION_GRANTED) {
            throw new SecurityException();
        }
        Peer.require(this, info.applicationInfo.uid, SERVER);
        return info.applicationInfo.uid;
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        try {
            int self = android.os.Process.myUid();
            mode = getIntent().getAction();
            if (Build.VERSION.SDK_INT != 36 || saved != null || !CLIENT.equals(getPackageName())
                    || !CLIENT.equals(Application.getProcessName()) || self < 10000 || self > 19999
                    || mode == null || !mode.matches("PASS|EXTRA|SHORT|STALE|FAIL|FD|WRONG|UNKNOWN|FIRST")) {
                end("FAIL");
                return;
            }
            uid = peer();
            main.postDelayed(() -> end("TIMEOUT"), 10000);
            bound = true;
            if (!bindService(new Intent(mode).setComponent(TARGET), this, BIND_AUTO_CREATE)) end("BIND");
        } catch (RuntimeException e) {
            end("PRECHECK");
        }
    }

    private void end(String result) {
        if (finished) return;
        current = false;
        finished = true;
        main.removeCallbacksAndMessages(null);
        if (bound) {
            bound = false;
            try { unbindService(this); } catch (RuntimeException e) { result = "CLOSE"; }
        }
        Log.i("REPLY_TRIAL", result);
        finish();
    }

    @Override public void onServiceDisconnected(ComponentName c) { end("DISCONNECT"); }
    @Override public void onBindingDied(ComponentName c) { end("DIED"); }
    @Override public void onNullBinding(ComponentName c) { end("NULL"); }
    @Override protected void onDestroy() {
        end("DESTROYED");
        super.onDestroy();
    }

    @Override public void onServiceConnected(ComponentName name, IBinder server) {
        if (finished || current || !TARGET.equals(name) || server == null
                || server instanceof Binder) {
            end("BAD_LINK");
            return;
        }
        current = true;
        new Thread(() -> {
            String result = "FAIL";
            try {
                if (peer() != uid || !server.isBinderAlive()) throw new IllegalStateException();
                boolean wrong = !IGms2Gca.DESCRIPTOR.equals(server.getInterfaceDescriptor());
                if ("WRONG".equals(mode) != wrong) throw new IllegalStateException();
                BoundRead reader = new BoundRead(server, () -> current);
                Binder token = new Binder();
                boolean accepted;
                try {
                    accepted = reader.review(CLIENT, token).version == 179;
                    if (!accepted) throw new IllegalStateException();
                } catch (SecurityException expected) {
                    accepted = false;
                }
                if (accepted != "PASS".equals(mode) || peer() != uid || !current
                        || !server.isBinderAlive()) throw new IllegalStateException();
                try {
                    reader.review(CLIENT, token);
                    throw new IllegalStateException();
                } catch (SecurityException expected) {
                    result = mode + (accepted ? "_ACCEPT" : "_DENY");
                }
            } catch (RuntimeException | RemoteException error) {
                result = "FAIL";
            }
            String report = result;
            main.post(() -> end(report));
        }, "reply-review").start();
    }
}
