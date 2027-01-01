// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.startupclient;

import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

public final class Run extends Activity {
    private final Handler main = new Handler(Looper.getMainLooper());
    private boolean done;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (state != null || !"org.redmagicworkstation.startupclient.COLD".equals(getIntent().getAction())
                || !(getApplication() instanceof Cold cold)) {
            complete("FAIL");
            return;
        }
        main.postDelayed(() -> complete("FAIL"), 11000);
        new Thread(() -> {
            try {
                String result = cold.take() ? "COLD_VERIFIED" : "COLD_REJECTED";
                main.post(() -> complete(result));
            } catch (Exception | LinkageError failure) {
                main.post(() -> complete("FAIL"));
            }
        }, "cold-readout").start();
    }

    private void complete(String result) {
        if (done) return;
        done = true;
        main.removeCallbacksAndMessages(null);
        Log.i("STARTUP_TRIAL", result);
        finish();
    }

    @Override protected void onDestroy() {
        if (!done) complete("FAIL");
        super.onDestroy();
    }
}
