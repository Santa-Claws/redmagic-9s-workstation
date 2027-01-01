// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat.review;

import android.content.Context;
import android.os.Looper;
import android.os.SystemClock;
import java.util.Objects;

/** A one-shot diagnostic. No generic flag key, supplied result, fallback or reusable snapshot. */
final class FlagLookup implements AutoCloseable {
    private static final String CORE = "com.google.android.gms";

    enum Rule {
        EXTERNAL_IDS("com.google.android.metrics", "add_external_experiment_ids"),
        BACKUP_LOG("com.google.android.gms.backup",
                "PhotosReliability__log_bbg1_backup_state_from_scheduled_task");

        private final String namespace;
        private final String key;
        Rule(String namespace, String key) {
            this.namespace = namespace;
            this.key = key;
        }
    }

    interface Listener {
        // Main thread only. A failed review always supplies null.
        void finished(ReviewSession.Result result, Preview preview);
    }

    static final class Preview {
        private final boolean value;
        private final long deadline;
        private boolean open = true;

        private Preview(boolean value, long deadline) {
            this.value = value;
            this.deadline = deadline;
        }

        boolean take() {
            if (Looper.myLooper() != Looper.getMainLooper() || !open
                    || SystemClock.elapsedRealtime() >= deadline) throw new SecurityException();
            open = false;
            return value;
        }
    }

    private final ReviewSession session;
    private Preview active;
    private boolean begun;
    private long deadline;

    FlagLookup(Context context, String process, ReviewSession.Checks checks, Rule rule,
            Listener listener) {
        Objects.requireNonNull(listener);
        if (rule == null || !CORE.equals(process) || !CORE.equals(context.getPackageName())) {
            throw new SecurityException();
        }
        Objects.requireNonNull(checks);
        session = new ReviewSession(context, process, (ctx, pkg) -> {
            String owner = OwnerCaller.snapshot(ctx, pkg);
            String peer = checks.snapshot(ctx, pkg);
            if (owner == null || owner.isBlank() || peer == null || peer.isBlank()) {
                throw new SecurityException();
            }
            return owner.length() + "/" + owner + peer;
        }, (result, caps) -> {
            if (result != ReviewSession.Result.MATCH) {
                listener.finished(result, null);
                return;
            }
            // TypedReview already checked every projected field against the signed holder.
            var group = caps.flags.get(rule.namespace);
            var flag = group == null ? null : group.get(rule.key);
            if (flag == null || flag.noneOfPermission() != null || flag.value()
                    || !CORE.equals(context.getPackageName())) {
                listener.finished(ReviewSession.Result.REJECTED, null);
                return;
            }
            if (SystemClock.elapsedRealtime() >= deadline) {
                listener.finished(ReviewSession.Result.TIMED_OUT, null);
                return;
            }
            Preview preview = active = new Preview(flag.value(), deadline);
            try {
                listener.finished(result, preview);
            } finally {
                preview.open = false;
                active = null;
            }
        });
    }

    void begin() {
        if (begun || Looper.myLooper() != Looper.getMainLooper()) throw new IllegalStateException();
        begun = true;
        deadline = SystemClock.elapsedRealtime() + ReviewSession.LIMIT_MS;
        // This method exists only on the holder-verifying session variant.
        session.beginTyped();
    }

    @Override public void close() {
        session.close();
        if (active != null) active.open = false;
    }
}
