// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.servicepair.receiver;

import android.app.Service;
import android.content.Intent;
import android.os.IBinder;
import android.util.Log;
import org.redmagicworkstation.servicepair.wire.ILookup;

public final class Lookup extends Service {
    @Override public IBinder onBind(Intent unused) {
        return new ILookup.Stub() {
            @Override public int lookup(String pkg, int state, String name) {
                Start.caller(Lookup.this, pkg);
                if (state != 0 || !"sample".equals(name)) throw new SecurityException("TRIAL_LOOKUP");
                Log.i("SERVICE_PEER", "LOOKUP_ACCEPTED");
                return 73;
            }
        };
    }
}
