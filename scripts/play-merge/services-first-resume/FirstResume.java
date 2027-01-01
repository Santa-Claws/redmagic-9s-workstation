// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat.review;

import android.app.Activity;
import android.app.Application;
import android.content.Context;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.Process;
import android.os.SystemClock;

/**
 * Single-use, foreground-only compatibility review in a private host build.
 * Lifecycle callbacks are advisory, never authentication or a grant.
 * @hide
 */
public final class FirstResume implements Application.ActivityLifecycleCallbacks {
    public static final boolean REVIEW = false;

    // Main thread only. Do not retain the Application or Activity in a static field.
    private static boolean claimed;

    public static void afterCreate(Application app) {
        if (!REVIEW || !onMain() || claimed) return;
        try {
            String process = Application.getProcessName();
            if (!eligible(Process.myUid(), process, app.getPackageName())) return;
            claimed = true;
            new FirstResume(app, app, process, new ReviewPeer(), ignored -> {}).start();
        } catch (RuntimeException unavailable) {
            // Nothing to deliver. Never change app startup on a failed review.
        }
    }

    static boolean eligible(int uid, String process, String owner) {
        return uid >= Process.FIRST_APPLICATION_UID && uid <= Process.LAST_APPLICATION_UID
                && ("com.google.android.gms".equals(process) || "com.android.vending".equals(process))
                && process.equals(owner);
    }

    interface Listener {
        void finished(ReviewSession.Result status);
    }

    private static final int NEW = 0, WAITING = 1, QUEUED = 2, RUNNING = 3, DONE = 4;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Application app;
    private final Listener listener;
    private final ReviewSession session;
    private Activity first;
    private long deadline;
    private boolean cleanupFailed;
    private int phase = NEW;

    FirstResume(Application app, Context context, String process, ReviewSession.Checks checks,
            Listener listener) {
        this.app = app;
        this.listener = listener;
        session = new ReviewSession(context, process, checks, (result, ignored) -> {
            if (phase != DONE) finish(result);
            else if (result == ReviewSession.Result.REJECTED) cleanupFailed = true;
        });
    }

    private static boolean onMain() {
        return Looper.myLooper() != null && Looper.myLooper() == Looper.getMainLooper();
    }

    void start() {
        if (!onMain() || phase != NEW) throw new IllegalStateException();
        deadline = SystemClock.elapsedRealtime() + ReviewSession.LIMIT_MS;
        phase = WAITING;
        try {
            app.registerActivityLifecycleCallbacks(this);
            if (phase != DONE && !main.postDelayed(
                    () -> finish(ReviewSession.Result.TIMED_OUT), ReviewSession.LIMIT_MS)) {
                finish(ReviewSession.Result.REJECTED);
            }
        } catch (RuntimeException unavailable) {
            finish(ReviewSession.Result.REJECTED);
        }
    }

    private void finish(ReviewSession.Result result) {
        if (phase == DONE) return;
        phase = DONE;
        first = null;
        main.removeCallbacksAndMessages(null);
        session.close();
        if (cleanupFailed) result = ReviewSession.Result.REJECTED;
        try {
            app.unregisterActivityLifecycleCallbacks(this);
        } catch (RuntimeException failed) {
            result = ReviewSession.Result.REJECTED;
        }
        if (result == ReviewSession.Result.MATCH && SystemClock.elapsedRealtime() >= deadline) {
            result = ReviewSession.Result.TIMED_OUT;
        }
        listener.finished(result);
    }

    @Override public void onActivityPostResumed(Activity activity) {
        if (!onMain() || phase == DONE || phase == NEW) return;
        if (activity == null || phase != WAITING) {
            finish(ReviewSession.Result.CANCELLED);
            return;
        }
        first = activity;
        phase = QUEUED;
        // Return from lifecycle dispatch before even registering the package receiver.
        if (!main.post(() -> {
            if (phase != QUEUED) return;
            if (SystemClock.elapsedRealtime() >= deadline) {
                finish(ReviewSession.Result.TIMED_OUT);
                return;
            }
            phase = RUNNING;
            session.beginBefore(deadline);
        })) finish(ReviewSession.Result.REJECTED);
    }

    private void leave(Activity activity) {
        if (onMain() && first != null && first == activity) finish(ReviewSession.Result.CANCELLED);
    }

    @Override public void onActivityPrePaused(Activity a) { leave(a); }
    @Override public void onActivityPaused(Activity a) { leave(a); }
    @Override public void onActivityStopped(Activity a) { leave(a); }
    @Override public void onActivityDestroyed(Activity a) { leave(a); }
    @Override public void onActivityCreated(Activity a, Bundle b) {}
    @Override public void onActivityStarted(Activity a) {}
    @Override public void onActivityResumed(Activity a) {}
    @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
}
