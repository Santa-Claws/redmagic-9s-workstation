// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat;

import static com.android.internal.gmscompat.GmsInfo.PACKAGE_GMS_CORE;
import static com.android.internal.gmscompat.GmsInfo.PACKAGE_PLAY_STORE;

/** Host diagnostics only. No Binder, install operation, session mutation or config publication. */
final class SessionReview {
    record Limits(long version, long core, long store) {
        // Read once on the owning thread before publication. Never keep the mutable parcel.
        static Limits copy(GmsCompatConfig config) {
            return config == null ? null : new Limits(config.version,
                    config.maxGmsCoreVersion, config.maxPlayStoreVersion);
        }
    }
    record Holder(String apkDigest, Limits limits) {}
    record Clock(long wallMs, long elapsedMs) {}
    // Local identity tokens, never serialized. The harness simulates trusted uid/process assignment.
    record Caller(int uid, String process) {}
    record Ticket(Caller caller, String target, Clock started) {}
    record Result(SessionReview owner, Ticket ticket, Caller caller, Clock end,
                  Holder observed, Limits reply, long proposedVersion) {}

    private final Caller store;
    private final Holder local;
    private final long catalogMs;
    private Clock first, high;
    private Ticket pending;
    private boolean invalid;

    SessionReview(Caller store, Holder local, long catalogMs) {
        if (store.uid < 10000 || store.uid > 19999 || !PACKAGE_PLAY_STORE.equals(store.process)
                || local.apkDigest == null || local.limits == null || catalogMs <= 0) {
            throw new IllegalArgumentException();
        }
        this.store = store;
        this.local = local;
        this.catalogMs = catalogMs;
    }

    // Synthetic one-second catalog window. Latch observed clock regressions, including after errors.
    private boolean valid(Clock now) {
        if (invalid || now == null || now.wallMs < catalogMs || now.elapsedMs < 0
                || now.wallMs - catalogMs > 1000
                || (first != null && now.elapsedMs - first.elapsedMs > 1000 - (first.wallMs - catalogMs))
                || (high != null && (now.wallMs < high.wallMs || now.elapsedMs < high.elapsedMs))) {
            invalid = true;
            return false;
        }
        if (first == null) first = now;
        high = now;
        return true;
    }

    // Latest request wins. Do no I/O or IPC while changing local state.
    synchronized Ticket begin(Caller origin, String target, Clock now, Limits cached) {
        if (origin != store) throw new SecurityException("caller");
        pending = null;
        if (!valid(now)) throw new SecurityException("clock");
        if (!PACKAGE_GMS_CORE.equals(target) && !PACKAGE_PLAY_STORE.equals(target))
            throw new SecurityException("target");
        if (!local.limits.equals(cached)) throw new SecurityException("cache");
        return pending = new Ticket(origin, target, now);
    }

    static SecurityException deny(String target, Result result) {
        if (result == null || result.owner == null) return new SecurityException("no authority");
        return new SecurityException(result.owner.review(target, result));
    }

    private synchronized String review(String target, Result result) {
        if (result.caller != store) return "caller";
        if (!valid(result.end)) return "clock";
        if (pending == null || result.ticket != pending) return "expired ticket";
        Ticket used = pending;
        pending = null;
        if (!used.target.equals(target)) return "target";
        if (result.end.elapsedMs - used.started.elapsedMs > 500) return "timeout";
        if (!local.equals(result.observed)) return "holder";
        if (result.reply == null) return "refresh failed";
        if (!local.limits.equals(result.reply)) return "reply";
        if (result.proposedVersion <= 0) return "missing version";
        long max = PACKAGE_GMS_CORE.equals(target) ? local.limits.core : local.limits.store;
        return result.proposedVersion > max ? "above cap" : "release blocked";
    }
}
