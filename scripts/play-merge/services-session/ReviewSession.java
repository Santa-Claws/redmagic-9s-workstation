// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat.review;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.ServiceConnection;
import android.os.Binder;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PatternMatcher;
import android.os.RemoteException;
import android.os.SystemClock;

import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

/**
 * One private protocol review. There is no default grant, startup hook or publication.
 * The owner supplies a trusted local check of caller, service and config generation.
 * The result describes one completed exchange only. Never cache it as authorization.
 */
final class ReviewSession implements ServiceConnection, AutoCloseable {
    interface Checks {
        // Run on a worker. Recheck every identity and throw if anything is unsupported.
        String snapshot(Context context, String process);
    }

    enum Result { MATCH, REJECTED, CANCELLED, TIMED_OUT }

    interface Listener {
        // On the main thread after cleanup. No data is returned on failure.
        void finished(Result result, Caps caps);
    }

    static final ComponentName TARGET = new ComponentName("org.redmagicworkstation.inert1011",
            "app.grapheneos.gmscompat.GmsCompatService");
    static final String HOLDER = "app.grapheneos.gmscompat.config";
    static final long LIMIT_MS = 5000;
    private static final int NEW = 0, CHECKING = 1, BINDING = 2, READING = 3, DONE = 4;

    // An unresponsive peer can block a synchronous call indefinitely. Limit both
    // running and queued work for the process. A timeout cannot stop that call.
    private static final ThreadPoolExecutor WORK = new ThreadPoolExecutor(0, 1, 5,
            TimeUnit.SECONDS, new ArrayBlockingQueue<>(1),
            job -> new Thread(job, "compat-review"));

    // Main-thread ownership also bounds pending Android bindings and receivers.
    private static ReviewSession active;

    private final Handler main = new Handler(Looper.getMainLooper());
    private final Context context;
    private final String process;
    private final Checks checks;
    private final Listener listener;
    private final Runnable timeout = () -> finish(Result.TIMED_OUT, null);
    private final BroadcastReceiver packages = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent intent) {
            if (intent == null || intent.getData() == null) {
                reject();
                return;
            }
            String name = intent.getData().getSchemeSpecificPart();
            if (HOLDER.equals(name) || TARGET.getPackageName().equals(name)
                    || process.equals(name)) reject();
        }
    };

    private boolean registered;
    private boolean attempted;
    private IBinder server;
    private long deadline;
    private volatile int phase = NEW;

    ReviewSession(Context context, String process, Checks checks, Listener listener) {
        this.context = Objects.requireNonNull(context);
        this.process = Objects.requireNonNull(process);
        this.checks = Objects.requireNonNull(checks);
        this.listener = Objects.requireNonNull(listener);
    }

    private static void onMain() {
        if (Looper.myLooper() != Looper.getMainLooper()) throw new IllegalStateException();
    }

    private boolean current(int expected) {
        return phase == expected && SystemClock.elapsedRealtime() < deadline;
    }

    private void reject() {
        finish(Result.REJECTED, null);
    }

    void begin() {
        onMain();
        if (phase != NEW) throw new IllegalStateException();
        if (active != null) {
            reject();
            return;
        }
        active = this;
        deadline = SystemClock.elapsedRealtime() + LIMIT_MS;
        phase = CHECKING;
        if (!("com.google.android.gms".equals(process) || "com.android.vending".equals(process))
                || !main.postDelayed(timeout, LIMIT_MS)) {
            reject();
            return;
        }
        try {
            IntentFilter changes = new IntentFilter();
            changes.addDataScheme("package");
            changes.addDataSchemeSpecificPart(HOLDER, PatternMatcher.PATTERN_LITERAL);
            changes.addDataSchemeSpecificPart(TARGET.getPackageName(), PatternMatcher.PATTERN_LITERAL);
            changes.addDataSchemeSpecificPart(process, PatternMatcher.PATTERN_LITERAL);
            changes.addAction(Intent.ACTION_PACKAGE_ADDED);
            changes.addAction(Intent.ACTION_PACKAGE_CHANGED);
            changes.addAction(Intent.ACTION_PACKAGE_REMOVED);
            changes.addAction(Intent.ACTION_PACKAGE_REPLACED);
            changes.addAction(Intent.ACTION_PACKAGE_FULLY_REMOVED);
            changes.addAction(Intent.ACTION_PACKAGE_DATA_CLEARED);
            changes.addAction(Intent.ACTION_PACKAGE_RESTARTED);
            changes.addAction(Intent.ACTION_PACKAGE_UNSTOPPED);
            context.registerReceiver(packages, changes, Context.RECEIVER_NOT_EXPORTED);
            registered = true;
            WORK.execute(() -> {
                if (!current(CHECKING)) return;
                try {
                    String first = checks.snapshot(context, process);
                    if (first == null || first.isBlank()) throw new SecurityException();
                    main.post(() -> bind(first));
                } catch (RuntimeException unavailable) {
                    main.post(this::reject);
                }
            });
        } catch (RuntimeException unavailable) {
            reject();
        }
    }

    private String initial;

    private void bind(String generation) {
        if (!current(CHECKING)) {
            reject();
            return;
        }
        initial = generation;
        phase = BINDING;
        boolean accepted;
        try {
            // Android expects unbind after a failed attempt, including a permission failure.
            attempted = true;
            accepted = context.bindService(new Intent().setComponent(TARGET), this,
                    Context.BIND_AUTO_CREATE);
        } catch (RuntimeException unavailable) {
            accepted = false;
        }
        if (!accepted) reject();
    }

    @Override public void onServiceConnected(ComponentName name, IBinder endpoint) {
        onMain();
        if (!current(BINDING) || !TARGET.equals(name) || endpoint == null
                || endpoint instanceof Binder) {
            reject();
            return;
        }
        server = endpoint;
        phase = READING;
        try {
            WORK.execute(() -> inspect(endpoint));
        } catch (RuntimeException unavailable) {
            reject();
        }
    }

    private void inspect(IBinder endpoint) {
        try {
            if (!current(READING) || !initial.equals(checks.snapshot(context, process))
                    || !current(READING)) throw new SecurityException();
            Caps caps;
            try (BoundRead reader = new BoundRead(endpoint, () -> current(READING))) {
                caps = reader.review(process, new Binder());
            }
            if (!current(READING) || !initial.equals(checks.snapshot(context, process))
                    || !current(READING)) throw new SecurityException();
            main.post(() -> finish(Result.MATCH, caps));
        } catch (RuntimeException | RemoteException unavailable) {
            main.post(this::reject);
        }
    }

    @Override public void onNullBinding(ComponentName name) { reject(); }
    @Override public void onBindingDied(ComponentName name) { reject(); }
    @Override public void onServiceDisconnected(ComponentName name) { reject(); }
    @Override public void close() { finish(Result.CANCELLED, null); }

    private void finish(Result result, Caps caps) {
        onMain();
        if (phase == DONE) return;
        if (result == Result.MATCH) {
            try {
                if (phase != READING || caps == null || server == null
                        || !server.isBinderAlive()) result = Result.REJECTED;
            } catch (RuntimeException failed) {
                result = Result.REJECTED;
            }
        }
        if (phase != NEW && SystemClock.elapsedRealtime() >= deadline) result = Result.TIMED_OUT;
        phase = DONE;
        main.removeCallbacksAndMessages(null);
        server = null;
        if (attempted) {
            try {
                context.unbindService(this);
            } catch (RuntimeException cleanupFailed) {
                result = Result.REJECTED;
            }
        }
        if (registered) {
            try {
                context.unregisterReceiver(packages);
            } catch (RuntimeException cleanupFailed) {
                result = Result.REJECTED;
            }
        }
        if (result == Result.MATCH && SystemClock.elapsedRealtime() >= deadline) {
            result = Result.TIMED_OUT;
        }
        if (active == this) active = null;
        listener.finished(result, result == Result.MATCH ? caps : null);
    }
}
