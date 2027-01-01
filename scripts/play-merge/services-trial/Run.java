// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.servicepair.client;

import android.app.Activity;
import android.app.Application;
import android.content.ComponentName;
import android.content.Intent;
import android.content.ServiceConnection;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.os.Binder;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Process;
import android.os.RemoteException;
import android.util.Log;
import java.util.Objects;
import org.redmagicworkstation.servicepair.wire.ILookup;
import org.redmagicworkstation.servicepair.wire.IStart;

/** Foreground, finite SDK trial. Every connection on main, every RPC off main. */
public final class Run extends Activity {
    private static final String CLIENT = "org.redmagicworkstation.servicepair.client";
    private static final String SERVER = "org.redmagicworkstation.servicepair.receiver";
    private static final String RIGHT = SERVER + ".START_TRIAL";
    private static final String TAG = "SERVICE_PAIR";
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Binder process = new Binder();
    private final Link start = new Link(true);
    private final Link lookup = new Link(false);
    private boolean finished, permitted, hold, waiting;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (saved != null || !CLIENT.equals(getPackageName()) || !CLIENT.equals(Application.getProcessName())
                || Build.VERSION.SDK_INT != 36 || Process.myUid() < Process.FIRST_APPLICATION_UID
                || Process.myUid() > Process.LAST_APPLICATION_UID) {
            end("FAIL");
            return;
        }
        hold = (CLIENT + ".HOLD").equals(getIntent().getAction());
        main.postDelayed(() -> end("TIMEOUT"), 15000);
        try {
            if (start.receiver() != lookup.receiver()) throw new IllegalStateException();
            permitted = checkSelfPermission(RIGHT) == PackageManager.PERMISSION_GRANTED;
            start.open();
        } catch (PackageManager.NameNotFoundException e) {
            end("UNRESOLVED");
        } catch (SecurityException e) {
            end(switch (String.valueOf(e.getMessage())) {
                case "TRIAL_SIGNER" -> "RECEIVER_REFUSED";
                case "TRIAL_STOPPED" -> "STOPPED";
                default -> "FAIL";
            });
        } catch (RuntimeException e) {
            end("FAIL");
        }
    }

    private void end(String result) {
        if (finished) return;
        finished = true;
        main.removeCallbacksAndMessages(null);
        boolean closed = start.close() & lookup.close();
        Log.i(TAG, closed ? result : "UNBIND_FAILED");
        finish();
    }

    @Override protected void onDestroy() {
        if (!finished) end("FAIL");
        super.onDestroy();
    }

    private final class Link implements ServiceConnection {
        final boolean primary;
        final ComponentName component;
        final IBinder.DeathRecipient death = () -> main.post(this::lost);
        private IBinder remote;
        private boolean requested;
        private int uid = -1;

        Link(boolean primary) {
            this.primary = primary;
            component = new ComponentName(SERVER, SERVER + (primary ? ".Start" : ".Lookup"));
        }

        int receiver() throws PackageManager.NameNotFoundException {
            ServiceInfo info = getPackageManager().getServiceInfo(component, 0);
            if (info.applicationInfo == null || !info.enabled || !info.exported
                    || !SERVER.equals(info.packageName) || !SERVER.equals(info.processName)
                    || !component.getClassName().equals(info.name)
                    || !Objects.equals(info.permission, primary ? RIGHT : null)) {
                throw new SecurityException();
            }
            int id = info.applicationInfo.uid;
            Peer.require(Run.this, id, SERVER);
            if ((info.applicationInfo.flags & ApplicationInfo.FLAG_STOPPED) != 0) {
                throw new SecurityException("TRIAL_STOPPED");
            }
            return id;
        }

        void open() {
            if (finished || requested) return;
            try {
                uid = receiver();
                requested = true;
                if (!bindService(new Intent().setComponent(component), this, BIND_AUTO_CREATE)) {
                    end("BIND_FAILED");
                }
            } catch (SecurityException e) {
                if (primary && requested && !permitted && close()) {
                    Log.i(TAG, "BIND_REFUSED");
                    lookup.open();
                } else {
                    end("FAIL");
                }
            } catch (PackageManager.NameNotFoundException | RuntimeException e) {
                end("FAIL");
            }
        }

        boolean close() {
            if (!requested) return true;
            requested = false;
            boolean ok = true;
            try {
                if (remote != null && remote.isBinderAlive()) remote.unlinkToDeath(death, 0);
            } catch (RuntimeException e) {
                ok = false;
            }
            remote = null;
            try {
                unbindService(this);
            } catch (IllegalArgumentException e) {
                // Android can refuse a protected bind without registering a connection.
                ok &= primary && !permitted;
            } catch (RuntimeException e) {
                ok = false;
            }
            return ok;
        }

        @Override public void onServiceConnected(ComponentName name, IBinder handle) {
            if (finished) return;
            if (!requested || remote != null || handle == null || !component.equals(name)
                    || (primary && !permitted)) {
                end("FAIL");
                return;
            }
            try {
                handle.linkToDeath(death, 0);
                remote = handle;
            } catch (RemoteException e) {
                end("FAIL");
                return;
            }
            new Thread(() -> {
                String outcome = "FAIL";
                try {
                    if (receiver() == uid && handle.isBinderAlive()) {
                        outcome = call(handle);
                        if (receiver() != uid || !handle.isBinderAlive()) outcome = "FAIL";
                    }
                } catch (PackageManager.NameNotFoundException | RemoteException
                        | RuntimeException | LinkageError e) {
                    outcome = "FAIL";
                }
                final String result = outcome;
                main.post(() -> complete(handle, result));
            }, "trial-call").start();
        }

        private String call(IBinder handle) throws RemoteException {
            if (primary) {
                if (!IStart.DESCRIPTOR.equals(handle.getInterfaceDescriptor())) return "FAIL";
                IStart api = IStart.Stub.asInterface(handle);
                try {
                    api.connect(CLIENT, CLIENT + ":wrong", process);
                    return "FAIL";
                } catch (SecurityException expected) {
                    if (!"TRIAL_START".equals(expected.getMessage())) return "FAIL";
                }
                return api.connect(CLIENT, CLIENT, process) == 41 ? "START" : "FAIL";
            }
            if (!ILookup.DESCRIPTOR.equals(handle.getInterfaceDescriptor())) return "FAIL";
            ILookup api = ILookup.Stub.asInterface(handle);
            try {
                api.lookup(CLIENT + ".wrong", 0, "sample");
                return "FAIL";
            } catch (SecurityException expected) {
                if (!"TRIAL_CLAIM".equals(expected.getMessage())) return "FAIL";
            }
            try {
                return api.lookup(CLIENT, 0, "sample") == 73 && permitted ? "PAIR" : "FAIL";
            } catch (SecurityException expected) {
                return !permitted && "TRIAL_SIGNER".equals(expected.getMessage())
                        ? "CLIENT_REFUSED" : "FAIL";
            }
        }

        void complete(IBinder handle, String result) {
            if (finished) return;
            if (!requested || remote != handle || !handle.isBinderAlive()) {
                end("FAIL");
            } else if (primary && result.equals("START")) {
                lookup.open();
            } else if (!primary && result.equals("PAIR")) {
                if (start.remote == null || !start.remote.isBinderAlive()) {
                    end("FAIL");
                } else if (hold) {
                    waiting = true;
                    Log.i(TAG, "READY");
                } else {
                    end("PAIR");
                }
            } else {
                end(result);
            }
        }

        void lost() {
            if (finished) return;
            if (!waiting) {
                end("FAIL");
                return;
            }
            if (!start.remote.isBinderAlive() && !lookup.remote.isBinderAlive()) {
                end("BOTH_DEAD");
            }
        }

        @Override public void onServiceDisconnected(ComponentName name) { lost(); }
        @Override public void onBindingDied(ComponentName name) { lost(); }
        @Override public void onNullBinding(ComponentName name) { end("FAIL"); }
    }
}
