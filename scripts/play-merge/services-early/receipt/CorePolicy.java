// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat.review;

import android.os.Process;
import android.os.SystemClock;

/**
 * Scoped to one private launch comparison. No global state, grant or broadcast.
 * The initial model is built into the image. A later live read can only reject it.
 * @hide
 */
public final class CorePolicy {
    private static final String CORE = "com.google.android.gms";
    private static final String METRICS = "com.google.android.metrics";
    private static final String IDS = "add_external_experiment_ids";
    private static final String BACKUP = "com.google.android.gms.backup";
    private static final String LOG = "PhotosReliability__log_bbg1_backup_state_from_scheduled_task";
    private static final long BUILD = 264032035L;

    private final int uid;
    private final String path;
    private final long updated;
    private final long deadline;
    private final boolean ids;
    private final boolean backup;

    private static boolean unconditional(Caps caps, String ns, String name) {
        Caps.Flag flag = caps.flags.get(ns).get(name);
        if (flag.noneOfPermission() != null || flag.value()) throw new SecurityException();
        return flag.value();
    }

    private CorePolicy(int uid, String path, long updated, Caps caps) {
        if (caps.version != 179) throw new SecurityException();
        this.uid = uid;
        this.path = path;
        this.updated = updated;
        this.deadline = SystemClock.elapsedRealtime() + 5000L;
        ids = unconditional(caps, METRICS, IDS);
        backup = unconditional(caps, BACKUP, LOG);
    }

    // Called only after matching self observations, before makeApplicationInner.
    // Decode the two reviewed values locally. No application Context or installed APK I/O.
    public static CorePolicy prepare(int uid, String process, String path, long build, long updated) {
        if (!CORE.equals(process) || build != BUILD || updated <= 0 || path == null
                || !path.startsWith("/data/app/") || !path.endsWith("/base.apk")
                || uid < Process.FIRST_APPLICATION_UID || uid > Process.LAST_APPLICATION_UID) {
            return null;
        }
        return new CorePolicy(uid, path, updated, Caps.decode(0x696e7fd320000021L));
    }

    long deadline() {
        return deadline;
    }

    // Use fields from the same signed package view as OwnerCaller. No extra cached lookup.
    public boolean same(int id, String name, String base, long build, long update) {
        return SystemClock.elapsedRealtime() < deadline && uid == id && CORE.equals(name)
                && path.equals(base) && build == BUILD && updated == update;
    }

    // Invoked after TypedReview compares all projected fields with the installed signed holder.
    boolean agrees(Caps current) {
        try {
            return SystemClock.elapsedRealtime() < deadline && current != null && current.version == 179
                    && ids == unconditional(current, METRICS, IDS)
                    && backup == unconditional(current, BACKUP, LOG);
        } catch (RuntimeException invalid) {
            return false;
        }
    }
}
