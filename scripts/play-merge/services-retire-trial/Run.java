// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.retiretrial.client;

import android.app.Activity;
import android.app.Application;
import android.content.*;
import android.content.pm.*;
import android.os.*;
import android.util.Log;
import java.util.ArrayList;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

/** Retain proxies intentionally. No retries or fallback after an unexpected result. */
public final class Run extends Activity {
    private static final String CLIENT = "org.redmagicworkstation.retiretrial.client";
    private static final String SERVER = "org.redmagicworkstation.retiretrial.receiver";
    private static final String RIGHT = SERVER + ".READ_TRIAL";
    private static final String TAG = "RETIRE_RUN";
    private static final long SAMPLE = 0x696e7fd320000021L;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ArrayList<Link> active = new ArrayList<>();
    private volatile boolean finished;
    private int uid;

    private static void check(boolean ok) {
        if (!ok) throw new IllegalStateException();
    }

    private int peer(ComponentName target) throws Exception {
        ServiceInfo info = getPackageManager().getServiceInfo(target, 0);
        check(info.enabled && info.exported && RIGHT.equals(info.permission)
                && SERVER.equals(info.packageName) && SERVER.equals(info.processName)
                && target.getClassName().equals(info.name)
                && (info.applicationInfo.flags & ApplicationInfo.FLAG_STOPPED) == 0
                && checkSelfPermission(RIGHT) == PackageManager.PERMISSION_GRANTED);
        Peer.require(this, info.applicationInfo.uid, SERVER);
        return info.applicationInfo.uid;
    }

    // Connection callbacks and release run on the main thread. The worker waits
    // for explicit callbacks and uses a queue barrier before the next binding.
    private final class Link implements ServiceConnection {
        final ComponentName target;
        final CompletableFuture<IBinder> ready = new CompletableFuture<>();
        IBinder handle;

        Link(String action) throws Exception {
            target = new ComponentName(SERVER, SERVER + (action.equals("STATUS") ? ".Status" : ".Start"));
            check(!finished && peer(target) == uid);
            main.post(() -> {
                if (finished) return;
                try {
                    active.add(this);
                    check(bindService(new Intent(action).setComponent(target), this, BIND_AUTO_CREATE));
                } catch (RuntimeException e) { end("BIND_FAILED"); }
            });
            handle = ready.get(4, TimeUnit.SECONDS);
            check(!finished && handle.isBinderAlive() && peer(target) == uid);
        }

        @Override public void onServiceConnected(ComponentName component, IBinder binder) {
            if (!target.equals(component) || binder == null || binder instanceof Binder
                    || !ready.complete(binder)) end("BAD_BIND");
        }
        @Override public void onNullBinding(ComponentName name) { end("NULL"); }
        @Override public void onBindingDied(ComponentName name) { end("DEAD"); }
        @Override public void onServiceDisconnected(ComponentName name) { end("LOST"); }

        void release() throws Exception {
            CompletableFuture<Boolean> released = new CompletableFuture<>();
            main.post(() -> {
                if (!active.remove(this)) return;
                try {
                    unbindService(this);
                    released.complete(true);
                } catch (RuntimeException e) { end("UNBIND_FAILED"); }
            });
            check(released.get(2, TimeUnit.SECONDS) && !finished);
        }
    }

    private int status(Link monitor) throws Exception {
        check(!finished);
        Parcel data = Parcel.obtain(), reply = Parcel.obtain();
        try {
            data.writeInterfaceToken(SERVER + ".Status");
            check(monitor.handle.transact(IBinder.FIRST_CALL_TRANSACTION, data, reply, 0));
            reply.readException();
            check(reply.dataAvail() == 4 && !reply.hasFileDescriptors());
            return reply.readInt();
        } finally {
            data.recycle();
            reply.recycle();
        }
    }

    private void await(Link monitor, int expected) throws Exception {
        long deadline = SystemClock.elapsedRealtime() + 3000;
        for (;;) {
            int observed = status(monitor);
            if (observed == expected) return;
            check(observed < expected && SystemClock.elapsedRealtime() < deadline);
            Thread.sleep(40);
        }
    }

    private void probe(Link link, boolean live) throws Exception {
        check(!finished && peer(link.target) == uid && link.handle.pingBinder());
        IGms2Gca service = IGms2Gca.Stub.asInterface(link.handle);
        check(IGms2Gca.DESCRIPTOR.equals(link.handle.getInterfaceDescriptor()));
        for (int i = 0; i < 2; i++) {
            long word;
            try {
                word = i == 0 ? service.connect(CLIENT, CLIENT, new Binder()) : service.getConfig();
            } catch (SecurityException denied) {
                if (live) throw denied;
                continue;
            }
            check(live && word == SAMPLE);
        }
        check(link.handle.pingBinder() && !finished);
    }

    private void test() throws Exception {
        uid = peer(new ComponentName(SERVER, SERVER + ".Status"));
        Link monitor = new Link("STATUS");
        int base = status(monitor);
        check((base & 65535) < 65000 && base >= 0 && base < 0x7ffd0000);
        Link hold = new Link("HOLD");
        Link first = new Link("A");
        probe(first, true);
        first.release();
        await(monitor, base + 1);
        probe(first, false);
        Log.i(TAG, "LIVE_RETIRED");

        Link cached = new Link("A");
        check(cached.handle == first.handle);
        probe(cached, false);
        cached.release();
        Log.i(TAG, "CACHED_DENIED");

        Link fresh = new Link("B");
        check(fresh.handle != first.handle && status(monitor) == base + 1);
        probe(fresh, true);
        probe(first, false);
        Log.i(TAG, "NEW_LIVE_OLD_DENIED");
        fresh.release();
        await(monitor, base + 2);
        hold.release();
        await(monitor, base + 2 + (1 << 16));
        probe(first, false);
        probe(fresh, false);
        Log.i(TAG, "DESTROYED_DENIED");

        Link next = new Link("A");
        check(next.handle != first.handle && next.handle != fresh.handle);
        probe(next, true);
        probe(first, false);
        probe(fresh, false);
        next.release();
        await(monitor, base + 3 + (2 << 16));
        probe(next, false);
        Log.i(TAG, "RECREATED_OK");
        monitor.release();
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        int self = android.os.Process.myUid();
        if (state != null || Build.VERSION.SDK_INT != 36 || self < 10000 || self > 19999
                || !CLIENT.equals(getPackageName()) || !CLIENT.equals(Application.getProcessName())
                || !"RETIRE".equals(getIntent().getAction())) {
            end("INVALID");
            return;
        }
        main.postDelayed(() -> end("TIMEOUT"), 20000);
        new Thread(() -> {
            try {
                test();
                main.post(() -> end("PASS"));
            } catch (Exception e) { main.post(() -> end("FAIL")); }
        }).start();
    }

    private void end(String result) {
        if (finished) return;
        finished = true;
        main.removeCallbacksAndMessages(null);
        for (Link link : active) {
            try { unbindService(link); }
            catch (RuntimeException e) { result = "CLEANUP_FAILED"; }
        }
        active.clear();
        Log.i(TAG, result);
        finish();
    }

    @Override protected void onPause() { end("PAUSED"); super.onPause(); }
    @Override protected void onDestroy() { end("CLOSED"); super.onDestroy(); }
}
