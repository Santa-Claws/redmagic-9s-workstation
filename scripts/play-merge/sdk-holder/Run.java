// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holdercheck;

import android.app.Activity;
import android.os.Bundle;
import android.os.Process;
import android.widget.TextView;
import java.io.FileDescriptor;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public final class Run extends Activity {
    private volatile String status = "PENDING";

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (!"org.redmagicworkstation.holdercheck.RUN".equals(getIntent().getAction())
                || Process.myUid() < Process.FIRST_APPLICATION_UID
                || Process.myUid() > Process.LAST_APPLICATION_UID) {
            finish();
            return;
        }
        TextView result = new TextView(this);
        result.setText("Checking the offline Play configuration");
        setContentView(result);
        new Thread(() -> {
            status = test();
            runOnUiThread(() -> {
                if (!isFinishing() && !isDestroyed()) result.setText("Offline holder 179   " + status);
            });
        }).start();
    }

    private String test() {
        try {
            byte[] data = PinnedHolder.readSnapshot(this);
            if (!Arrays.equals(data, PinnedHolder.readSnapshot(this))) return "FAIL_READ";
            // Recognize one reviewed input only. Never execute flags or evaluate stub rules.
            String text = new String(data, StandardCharsets.UTF_8);
            String tag = "\n[[versionMap]]\n";
            int start = text.indexOf(tag);
            int end = text.indexOf("\n[[", start + tag.length());
            if (start < 0 || end < 0 || start != text.lastIndexOf(tag)) return "FAIL_SECTION";
            String section = text.substring(start + tag.length(), end);
            String rows = section.replaceAll("(?m)^#[^\\n]*\\n", "").replaceAll("\\n+", "\n").trim();
            if (!"[1000]\n242199999 84459999\n[1008]\n245099999 84459999".equals(rows))
                return "FAIL_ROWS";
            return "PASS";
        } catch (SecurityException denied) {
            return "FAIL_IDENTITY";
        } catch (Exception | LinkageError unavailable) {
            return "FAIL_API";
        }
    }

    @Override public void dump(String prefix, FileDescriptor fd, PrintWriter writer, String[] args) {
        writer.println(prefix + "HOLDER_TRIAL " + status);
    }
}
