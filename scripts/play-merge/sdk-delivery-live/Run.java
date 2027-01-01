// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.holderparser;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.os.Process;
import android.widget.TextView;
import java.io.FileDescriptor;
import java.io.PrintWriter;
import java.util.UUID;

public final class Run extends Activity {
    private static final String TOKEN = UUID.randomUUID().toString();
    private static final Live TEST = new Live(60_000);
    private static final String PREFIX = "org.redmagicworkstation.deliverylive.reader.";

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (Process.myUid() < Process.FIRST_APPLICATION_UID
                || Process.myUid() > Process.LAST_APPLICATION_UID
                || android.os.Build.VERSION.SDK_INT != 36) {
            finish();
            return;
        }
        TextView label = new TextView(this);
        label.setText("Disposable configuration replacement test");
        setContentView(label);
        if (state == null) signal(getIntent());
        else if (TEST.status().equals("NEW")) TEST.signal(getApplicationContext(), "");
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        signal(intent);
    }

    private void signal(Intent intent) {
        String action = intent.getAction();
        if (action != null && action.startsWith(PREFIX) && action.length() <= PREFIX.length() + 8)
            TEST.signal(getApplicationContext(), action.substring(PREFIX.length()));
    }

    @Override public void dump(String prefix, FileDescriptor fd, PrintWriter out, String[] args) {
        out.println(prefix + "DELIVERY_LIVE " + TOKEN + " " + TEST.status());
    }
}
