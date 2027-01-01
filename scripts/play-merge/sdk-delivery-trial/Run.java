// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holderparser;

import android.app.Activity;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.os.Process;
import android.widget.TextView;
import java.io.FileDescriptor;
import java.io.PrintWriter;
import java.util.Arrays;

public final class Run extends Activity {
    private volatile String status = "PENDING";

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (!"org.redmagicworkstation.deliverytrial.reader.RUN".equals(getIntent().getAction())
                || Process.myUid() < Process.FIRST_APPLICATION_UID
                || Process.myUid() > Process.LAST_APPLICATION_UID
                || android.os.Build.VERSION.SDK_INT != 36) {
            finish();
            return;
        }
        TextView result = new TextView(this);
        result.setText("Checking disposable configuration");
        setContentView(result);
        new Thread(() -> {
            status = inspect();
            runOnUiThread(() -> {
                if (!isFinishing() && !isDestroyed()) result.setText("Delivery trial   " + status);
            });
        }).start();
    }

    private String inspect() {
        try {
            // Separate visibility from authentication. Never accept caller input.
            getPackageManager().getPackageInfo(PinnedHolder.NAME, PackageManager.PackageInfoFlags.of(0));
            byte[] a;
            try {
                a = PinnedHolder.readSnapshot(this);
            } catch (SecurityException rejected) {
                return "DENIED";
            }
            // An initial success followed by failure is never a clean rejection.
            if (!Arrays.equals(a, PinnedHolder.readSnapshot(this))) return "FAIL";
            return "PASS".equals(Probe.test(a)) ? "PASS" : "FAIL";
        } catch (PackageManager.NameNotFoundException missing) {
            return "UNSEEN";
        } catch (RuntimeException | LinkageError failed) {
            return "FAIL";
        }
    }

    @Override public void dump(String prefix, FileDescriptor fd, PrintWriter out, String[] args) {
        out.println(prefix + "DELIVERY_TRIAL " + status);
    }
}
