// SPDX-License-Identifier: Apache-2.0
package com.android.server.am;

import android.app.IApplicationThread;
import android.content.pm.ApplicationInfo;
import android.os.Handler;
import android.os.IBinder;
import com.android.internal.os.BackgroundThread;
import com.android.server.LocalManagerRegistry;
import com.android.server.pm.PackageManagerLocal;
import java.util.List;
import java.util.function.Consumer;

// Shape-only doubles for the exact descriptors referenced by OwnerAttach.class.
class ActiveInstrumentation {}
class NativeApplicationThreadWrapper implements IApplicationThread {
    public IBinder asBinder() { throw new AssertionError("native thread reached capture"); }
}
class ProcessRecord {
    OwnerAttach mOwnerAttachCheck;
    ApplicationInfo info = new ApplicationInfo();
    String processName = "fixture", sdkSandboxClientAppPackage, sdkSandboxClientAppVolumeUuid;
    int uid = Replay.UID, startUid = uid, userId;
    long seq = Replay.SEQ;
    boolean isolated, isSdkSandbox, pending, finishing, wrapper, killed;
    IApplicationThread active;
    IApplicationThread getThread() { return active; }
    boolean isThreadReady() { return active != null && !finishing; }
    int getPid() { return Replay.PID; }
    int getStartUid() { return startUid; }
    long getStartSeq() { return seq; }
    boolean isPersistent() { return false; }
    boolean isPendingStart() { return pending; }
    boolean isUsingWrapper() { return wrapper; }
    boolean isKilled() { return killed; }
    boolean isKilledByAm() { return false; }
    boolean isDebugging() { return false; }
    String getWaitingToKill() { return null; }
    String getIsolatedEntryPoint() { return null; }
    ActiveInstrumentation getActiveInstrumentation() { return null; }
}
class ActivityManagerService {
    final PidMap mPidsSelfLocked = new PidMap();
    class PidMap {
        ProcessRecord entry;
        ProcessRecord get(int pid) {
            assert Thread.holdsLock(ActivityManagerService.this) && Thread.holdsLock(this);
            assert pid == Replay.PID;
            return entry;
        }
    }
}
class OwnerPackages {
    private String path;
    static OwnerPackages capture(int uid, String name, ApplicationInfo app) {
        assert uid == Replay.UID && name.equals("fixture");
        var result = new OwnerPackages();
        result.path = app.sourceDir;
        return result;
    }
    boolean stillMatches(ApplicationInfo app) { return path.equals(app.sourceDir); }
    boolean review(PackageManagerLocal.UnfilteredSnapshot snapshot) {
        Replay r = (Replay) snapshot;
        r.unlocked();
        assert r.opened == 1 && r.closed == 0;
        r.reviewed++;
        r.duringReview.run();
        return r.accept;
    }
}

public final class Replay implements PackageManagerLocal.UnfilteredSnapshot {
    static final int PID = 893, UID = 10255;
    static final long SEQ = 0x100000009L;
    final ActivityManagerService service = new ActivityManagerService();
    final ProcessRecord app = new ProcessRecord();
    final Handler queue = new Handler();
    boolean live = true, accept = true;
    int lookups, opened, reviewed, closed;
    Runnable duringReview = () -> {};
    final IBinder binder = () -> live;
    final IApplicationThread proxy = () -> binder;

    Replay() {
        service.mPidsSelfLocked.entry = app;
        BackgroundThread.queue = queue;
        LocalManagerRegistry.source = () -> {
            unlocked();
            lookups++;
            return (PackageManagerLocal) () -> {
                unlocked();
                opened++;
                return this;
            };
        };
    }

    void unlocked() {
        assert !Thread.holdsLock(service) && !Thread.holdsLock(service.mPidsSelfLocked);
    }

    public void close() {
        unlocked();
        closed++;
        assert reviewed == 1 && closed == 1;
    }

    void observe(IApplicationThread thread, boolean ordinary) {
        synchronized (service) {
            OwnerAttach.observe(service, app, thread, PID, UID, SEQ, app.info, ordinary);
        }
        assert queue.posts == 0 && lookups == 0;
    }

    OwnerAttach bind() {
        observe(proxy, true);
        assert app.mOwnerAttachCheck != null;
        // Distinct active thread object forwarding the original Binder.
        app.active = proxy::asBinder;
        assert app.active != proxy && app.active.asBinder() == binder;
        return app.mOwnerAttachCheck;
    }

    void finish(int pid, int uid, long seq, int posts) {
        synchronized (service) {
            OwnerAttach.finish(service, app, pid, uid, seq);
            assert app.mOwnerAttachCheck == null;
            OwnerAttach.finish(service, app, PID, UID, SEQ);
        }
        assert queue.posts == posts && lookups == 0;
    }

    void drain(int expected) {
        Runnable task = queue.task;
        queue.task = null;
        task.run();
        assert lookups == expected && opened == expected && reviewed == expected && closed == expected;
        assert app.mOwnerAttachCheck == null && queue.posts == 1 && queue.task == null;
    }

    static void guards() {
        Replay r = new Replay();
        r.observe(new NativeApplicationThreadWrapper(), true);
        assert r.app.mOwnerAttachCheck == null;
        OwnerAttach.observe(r.service, r.app, r.proxy, PID, UID, SEQ, r.app.info, true);
        assert r.app.mOwnerAttachCheck == null;
        r.observe(r.proxy, true);
        assert r.app.mOwnerAttachCheck != null;
        r.observe(r.proxy, false);
        assert r.app.mOwnerAttachCheck == null;
        r.finish(PID, UID, SEQ, 0);
        for (int i = 0; i < 3; i++) {
            r = new Replay();
            r.bind();
            r.finish(i == 0 ? PID + 1 : PID, i == 1 ? UID + 1 : UID, i == 2 ? 9 : SEQ, 0);
        }
        r = new Replay();
        r.bind();
        r.queue.accepting = false;
        r.finish(PID, UID, SEQ, 1);
        assert r.queue.task == null;
    }

    static void races() throws Exception {
        // Observe the private result as well as running the posted callback,
        // since the production observer deliberately discards the result.
        var review = OwnerAttach.class.getDeclaredMethod("reviewAfterAttach");
        review.setAccessible(true);
        for (Consumer<Replay> change : List.<Consumer<Replay>>of(
                r -> r.live = false, r -> r.app.killed = true, r -> r.app.seq++,
                r -> r.app.startUid++, r -> r.app.uid++, r -> r.app.userId++,
                r -> r.app.pending = true, r -> r.app.finishing = true,
                r -> r.app.wrapper = true, r -> r.app.isolated = true,
                r -> r.app.isSdkSandbox = true, r -> r.app.sdkSandboxClientAppPackage = "client",
                r -> r.app.active = null, r -> r.app.active = () -> () -> true,
                r -> r.app.info.sourceDir += ".changed",
                r -> r.service.mPidsSelfLocked.entry = new ProcessRecord())) {
            Replay early = new Replay();
            early.bind();
            change.accept(early);
            early.finish(PID, UID, SEQ, 0);

            Replay queued = new Replay();
            queued.bind();
            queued.finish(PID, UID, SEQ, 1);
            change.accept(queued);
            queued.drain(0);

            Replay late = new Replay();
            OwnerAttach check = late.bind();
            late.finish(PID, UID, SEQ, 1);
            late.duringReview = () -> change.accept(late);
            assert Boolean.FALSE.equals(review.invoke(check));
            assert late.closed == 1 && late.app.mOwnerAttachCheck == null;
        }
        for (boolean accept : new boolean[]{false, true}) {
            Replay r = new Replay();
            OwnerAttach check = r.bind();
            r.finish(PID, UID, SEQ, 1);
            r.accept = accept;
            assert Boolean.valueOf(accept).equals(review.invoke(check));
            assert r.closed == 1;
        }
    }

    public static void main(String[] args) throws Exception {
        if (!Replay.class.desiredAssertionStatus()) throw new AssertionError();
        guards();
        races();
        for (boolean failure : new boolean[]{false, true}) {
            Replay r = new Replay();
            r.bind();
            r.finish(PID, UID, SEQ, 1);
            if (failure) r.duringReview = () -> { throw new IllegalStateException(); };
            r.drain(1);
        }
        System.out.println("PASS OwnerAttach bytecode, simulated bind/finish, 16 changes at three boundaries, PM cleanup");
    }
}
