// SPDX-License-Identifier: Apache-2.0
package com.android.server.am;

import android.app.IApplicationThread;
import android.content.pm.ApplicationInfo;
import android.os.IBinder;
import android.os.Process;

import com.android.internal.os.BackgroundThread;
import com.android.server.LocalManagerRegistry;
import com.android.server.pm.PackageManagerLocal;

/** Disposable attach observer. Does not affect binding, permissions or compatibility state. */
final class OwnerAttach {
    private final ActivityManagerService service;
    private final ProcessRecord record;
    private final int pid;
    private final int uid;
    private final long sequence;
    private final IBinder binder;
    private final OwnerPackages packages;

    private OwnerAttach(ActivityManagerService service, ProcessRecord record, int pid, int uid,
            long sequence, IBinder binder, OwnerPackages packages) {
        this.service = service;
        this.record = record;
        this.pid = pid;
        this.uid = uid;
        this.sequence = sequence;
        this.binder = binder;
        this.packages = packages;
    }

    // Called under ActivityManagerService immediately before normal bindApplication.
    static void observe(ActivityManagerService service, ProcessRecord app, IApplicationThread thread,
            int pid, int uid, long sequence, ApplicationInfo info, boolean ordinary) {
        if (!Thread.holdsLock(service)) return;
        app.mOwnerAttachCheck = null;
        if (!ordinary || pid <= 0 || pid == Process.myPid() || sequence <= 0
                || thread instanceof NativeApplicationThreadWrapper) return;
        try {
            if (info != app.info || app.getThread() != null) return;
            var capture = OwnerPackages.capture(uid, app.processName, info);
            if (capture == null || !info.sourceDir.startsWith("/data/app/")) return;
            var candidate = new OwnerAttach(service, app, pid, uid, sequence, thread.asBinder(), capture);
            if (candidate.current(false)) app.mOwnerAttachCheck = candidate;
        } catch (RuntimeException unavailable) {
            // No fallback or alternate bind.
        }
    }

    // Successful finish only. Consume once, even when the caller or record has changed.
    static void finish(ActivityManagerService service, ProcessRecord app, int pid, int uid, long sequence) {
        if (!Thread.holdsLock(service)) return;
        var candidate = app.mOwnerAttachCheck;
        app.mOwnerAttachCheck = null;
        if (candidate == null || candidate.service != service || candidate.record != app
                || candidate.pid != pid || candidate.uid != uid || candidate.sequence != sequence) return;
        try {
            if (candidate.current(true)) {
                BackgroundThread.getHandler().post(candidate::observeAfterAttach);
            }
        } catch (RuntimeException unavailable) {
            // No retry or concurrent observer registration.
        }
    }

    // Hold only the AMS monitor and briefly the PID map, in the same order as attach.
    private boolean current(boolean attached) {
        if (!Thread.holdsLock(service) || record.getPid() != pid || record.uid != uid
                || record.getStartUid() != uid || record.getStartSeq() != sequence
                || record.userId != 0 || record.isolated || record.isSdkSandbox
                || record.sdkSandboxClientAppPackage != null || record.sdkSandboxClientAppVolumeUuid != null
                || record.isPersistent() || record.isPendingStart() || record.isUsingWrapper()
                || record.getIsolatedEntryPoint() != null || record.getActiveInstrumentation() != null
                || record.isDebugging() || record.isKilled() || record.isKilledByAm()
                || record.getWaitingToKill() != null || binder == null || !binder.isBinderAlive()
                || !packages.stillMatches(record.info)) return false;
        var active = record.getThread();
        // The active thread is ApplicationThreadDeferred. It forwards the underlying binder.
        if (attached ? !record.isThreadReady() || active == null || active.asBinder() != binder
                : active != null) return false;
        synchronized (service.mPidsSelfLocked) {
            return service.mPidsSelfLocked.get(pid) == record;
        }
    }

    private void observeAfterAttach() {
        try {
            reviewAfterAttach();
        } catch (RuntimeException unavailable) {
            // No log or persistent state.
        }
    }

    private boolean reviewAfterAttach() {
        if (Thread.holdsLock(service)) return false;
        synchronized (service) {
            if (!current(true)) return false;
        }
        PackageManagerLocal pm = LocalManagerRegistry.getManager(PackageManagerLocal.class);
        if (pm == null) return false;
        try (var snapshot = pm.withUnfilteredSnapshot()) {
            if (!packages.review(snapshot)) return false;
        }
        synchronized (service) {
            return current(true);
        }
    }
}
