// SPDX-License-Identifier: Apache-2.0
package android.app;

import android.app.ActivityThread.AppBindData;
import android.content.pm.ApplicationInfo;
import android.os.Bundle;

import com.android.internal.gmscompat.review.CorePolicy;

/** Main-thread bind local. Every comparison is single-use, including failures. */
final class PreparedLaunch {
    private static final String CORE = "com.google.android.gms";
    private final OwnerObservation observation;
    private CorePolicy policy;
    private boolean begun;
    private boolean consumed;

    private PreparedLaunch(OwnerObservation observation) {
        this.observation = observation;
    }

    static PreparedLaunch begin(OwnerObservation first, String process) {
        return first != null && CORE.equals(process) ? new PreparedLaunch(first) : null;
    }

    void prepare(Bundle reply, AppBindData data, ApplicationInfo loaded, int uid, int user,
            String process, boolean initial) {
        if (begun || consumed) {
            consumed = true;
            policy = null;
            return;
        }
        begun = true;
        try {
            if (CORE.equals(process)
                    && observation.same(reply, data, loaded, uid, user, process, initial)) {
                policy = CorePolicy.prepare(uid, process, loaded.sourceDir, loaded.longVersionCode,
                        observation.updated());
            }
        } catch (RuntimeException invalid) {
            policy = null;
        }
    }

    // Transfer only to a bounded foreground comparison. The local is retired even on failure.
    CorePolicy take(Bundle reply, AppBindData data, ApplicationInfo loaded, int uid, int user,
            String process, boolean initial) {
        if (consumed) return null;
        consumed = true;
        CorePolicy p = policy;
        policy = null;
        if (p != null && CORE.equals(process)
                && observation.same(reply, data, loaded, uid, user, process, initial)
                && p.same(uid, process, loaded.sourceDir, loaded.longVersionCode, observation.updated())) {
            return p;
        }
        return null;
    }
}
