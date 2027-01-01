package org.redmagicworkstation.bindtrial;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Intent;
import android.content.ServiceConnection;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Process;
import android.os.RemoteException;
import android.widget.TextView;
import java.io.FileDescriptor;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class Run extends Activity {
    private final Handler main = new Handler(android.os.Looper.getMainLooper());
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final ArrayList<ServiceConnection> bindings = new ArrayList<>();
    private final IBinder[] peers = new IBinder[3];
    private TextView label;
    private volatile String status = "PENDING";
    private boolean started;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        label = new TextView(this);
        label.setText("BINDER_TRIAL PENDING");
        setContentView(label);
        if (!"org.redmagicworkstation.bindtrial.RUN".equals(getIntent().getAction())) {
            complete("FAIL_ACTION");
            return;
        }
        main.postDelayed(() -> complete("TIMEOUT"), 12000);
        PackageManager pm = getPackageManager();
        try {
            if (pm.getPackageUid(Probe.RECEIVER, 0) == Process.myUid()
                    || pm.checkSignatures(Probe.CLIENT, Probe.RECEIVER)
                    != PackageManager.SIGNATURE_MATCH) {
                complete("FAIL_PAIR");
                return;
            }
            connect(0, Probe.RECEIVER, Probe.class);
            connect(1, Probe.CLIENT, Probe.class);
            connect(2, Probe.CLIENT, Relay.class);
        } catch (PackageManager.NameNotFoundException | RuntimeException e) {
            complete("FAIL_SETUP");
        }
    }

    private void connect(int i, String pkg, Class<?> type) {
        ComponentName expected = new ComponentName(pkg, type.getName());
        ServiceConnection conn = new ServiceConnection() {
            @Override public void onServiceConnected(ComponentName name, IBinder service) {
                if (!status.equals("PENDING") || started) return;
                if (!expected.equals(name)) {
                    complete("FAIL_COMPONENT");
                    return;
                }
                peers[i] = service;
                for (IBinder peer : peers) if (peer == null) return;
                started = true;
                worker.execute(() -> {
                    String result = test();
                    main.post(() -> complete(result));
                });
            }
            @Override public void onServiceDisconnected(ComponentName name) { complete("FAIL_LOST"); }
            @Override public void onBindingDied(ComponentName name) { complete("FAIL_DIED"); }
            @Override public void onNullBinding(ComponentName name) { complete("FAIL_NULL"); }
        };
        if (!bindService(new Intent().setComponent(expected), conn, BIND_AUTO_CREATE)) {
            unbindService(conn);
            throw new IllegalStateException();
        }
        bindings.add(conn);
    }

    private String test() {
        try {
            if (!Probe.ask(peers[0], Probe.CHECK, null)) return "FAIL_ORDINARY";
            if (!Probe.ask(peers[1], Probe.CHECK, null)) return "FAIL_SELF";
            if (!Probe.ask(peers[2], Probe.FORWARD, peers[0])) return "FAIL_ISOLATED";
            return "PASS";
        } catch (RemoteException | RuntimeException e) {
            return "FAIL_IPC";
        }
    }

    private void complete(String result) {
        if (!status.equals("PENDING")) return;
        status = result;
        label.setText("BINDER_TRIAL " + result);
        main.removeCallbacksAndMessages(null);
        worker.shutdownNow();
        for (ServiceConnection conn : bindings) unbindService(conn);
        bindings.clear();
    }

    @Override protected void onDestroy() {
        complete("CANCELLED");
        super.onDestroy();
    }

    @Override public void dump(String prefix, FileDescriptor fd, PrintWriter writer, String[] args) {
        writer.println(prefix + "BINDER_TRIAL " + status);
    }
}
