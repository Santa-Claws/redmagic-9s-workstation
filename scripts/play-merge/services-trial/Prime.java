// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.servicepair.receiver;

import android.app.Activity;
import android.os.Bundle;
import android.util.Log;

/** The SDK trial binds only after an independent, explicit foreground launch. */
public final class Prime extends Activity {
    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        Log.i("SERVICE_PEER", "PRIMED");
        finish();
    }
}
