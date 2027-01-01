// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.startupclient;

import android.app.Application;
import android.os.SystemClock;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;

/** Disposable application. No production package or framework entry invokes this. */
public final class Cold extends Application {
    private FutureTask<Boolean> attempt;
    private long deadline;
    private boolean consumed;

    @Override public void onCreate() {
        super.onCreate();
        if (StartupLink.measure(this) || StartupLink.trial(this)) return; // No main-thread IPC.
        deadline = SystemClock.elapsedRealtime() + 10000;
        attempt = new FutureTask<>(() -> {
            if (StartupLink.measure(this)) throw new IllegalStateException();
            return StartupLink.trial(this);
        });
        new Thread(attempt, "cold-receiver").start();
    }

    synchronized boolean take() throws Exception {
        if (attempt == null || consumed) throw new IllegalStateException();
        consumed = true;
        long budget = deadline - SystemClock.elapsedRealtime();
        if (budget <= 0) throw new IllegalStateException();
        boolean result = attempt.get(budget, TimeUnit.MILLISECONDS);
        if (SystemClock.elapsedRealtime() >= deadline) throw new IllegalStateException();
        return result;
    }
}
