// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.firststart;

import android.app.Activity;
import android.os.Bundle;

public final class Probe extends Activity {
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        ((Sample) getApplication()).sample(true);
        finish();
    }
}
